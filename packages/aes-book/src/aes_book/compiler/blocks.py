"""AST -> Source Block construction with stable IDs and locations."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace
from typing import Any

from aes_book.compiler.errors import CompileError, CompileLimitError
from aes_book.compiler.ids import heading_hash, logical_block_id, snapshot_block_id
from aes_book.compiler.locations import location_for_line_range
from aes_book.compiler.model import (
    BlockAnnotation,
    BlockEdge,
    BlockType,
    CompileDiagnostic,
    DiagnosticLevel,
    EdgeType,
    SourceBlock,
    SourceResource,
)
from aes_book.compiler.parser import MarkdownTree, Node, token_text
from aes_book.model import SnapshotMetadata
from aes_core.errors import ErrorCode

EXECUTABLE_LANGUAGES = {
    "python", "py", "sh", "bash", "zsh", "powershell", "powershell_console",
    "js", "javascript", "ts", "typescript", "ruby", "rb", "perl", "php",
    "lua", "r", "sql",
}
STRUCTURAL_TOKEN_TYPES = {"document", "thead_open", "tbody_open", "inline"}


@dataclass
class HeadingStack:
    items: list[str] = field(default_factory=list)

    def push(self, level: int, text: str) -> None:
        if level < 1:
            level = 1
        del self.items[level - 1 :]
        while len(self.items) < level - 1:
            self.items.append("")
        self.items.append(text.strip())

    def path(self) -> list[str]:
        return list(self.items)


@dataclass
class FileCompileResult:
    document_id: str
    blocks: list[SourceBlock]
    edges: list[BlockEdge]
    annotations: list[BlockAnnotation]
    resources: list[SourceResource]
    diagnostics: list[CompileDiagnostic]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _token_line_range(token: Any) -> tuple[int, int] | None:
    mapping = getattr(token, "map", None)
    if not mapping:
        return None
    return int(mapping[0]) + 1, int(mapping[1])


def _slice_lines(lines: list[str], start: int, end: int) -> str:
    return "\n".join(lines[start - 1 : end])


def _heading_text(node: Node) -> str:
    for child in node.children:
        if child.token.type == "inline":
            return "".join(
                token.content if token.type != "softbreak" else " "
                for token in child.token.children or []
            ).strip()
    return ""


def _alignment_from_delimiter(line: str) -> list[str]:
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return [
        "center" if cell.startswith(":") and cell.endswith(":") and len(cell) >= 3
        else "right" if cell.endswith(":") else "left" if cell.startswith(":") else ""
        for cell in cells
    ]


def _table_cells(node: Node) -> list[list[str]]:
    rows: list[list[str]] = []

    def tr_nodes(current: Node) -> list[Node]:
        found: list[Node] = []
        for child in current.children:
            if child.token.type == "tr_open":
                found.append(child)
            else:
                found.extend(tr_nodes(child))
        return found

    for tr in tr_nodes(node):
        cells: list[str] = []
        for cell in tr.children:
            if cell.token.type not in ("th_open", "td_open"):
                continue
            inline = next((c for c in cell.children if c.token.type == "inline"), None)
            cells.append(
                "".join(
                    token.content if token.type != "softbreak" else "\n"
                    for token in (inline.token.children if inline else [])
                )
                if inline
                else ""
            )
        rows.append(cells)
    return rows


def _collect_inline_refs(
    node: Node, out: list[tuple[str, str, str]]
) -> list[tuple[str, str, str]]:
    """Collect (kind, target, alt_or_title) from inline tokens recursively."""
    if node.token.type == "inline":
        for token in node.token.children or []:
            if token.type == "image":
                target = token.attrGet("src") or ""
                alt = token.content or ""
                out.append(("IMAGE", target, alt))
            elif token.type == "link_open":
                target = token.attrGet("href") or ""
                title = token.attrGet("title") or ""
                out.append(("LINK", target, title))
    else:
        for child in node.children:
            _collect_inline_refs(child, out)
    return out


class BlockBuilder:
    """Deterministic single-file AST -> SourceBlock construction."""

    def __init__(
        self,
        snapshot: SnapshotMetadata,
        file_path: str,
        text: str,
        lines: list[str],
        *,
        max_blocks: int = 20000,
        max_depth: int = 64,
        from_experiment: bool = False,
    ) -> None:
        self.snapshot = snapshot
        self.file_path = file_path
        self.text = text
        self.lines = lines
        self.max_blocks = max_blocks
        self.max_depth = max_depth
        self.from_experiment = from_experiment
        self.blocks: list[SourceBlock] = []
        self.edges: list[BlockEdge] = []
        self.annotations: list[BlockAnnotation] = []
        self.resources: list[SourceResource] = []
        self.diagnostics: list[CompileDiagnostic] = []
        self.heading_stack = HeadingStack()
        self.ordinal = 0
        self._logical_occurrences: dict[tuple[str, str, str], int] = {}
        self._container_stack: list[str] = []
        self._tree: MarkdownTree | None = None
        self.document_id = ""

    def build(self, tree: MarkdownTree, document_id: str) -> FileCompileResult:
        self._tree = tree
        self.document_id = document_id
        self._document_block(document_id)
        self._walk(tree.root, depth=0)
        self._link_previous_next()
        self._emit_inline_resources()
        return FileCompileResult(
            document_id=document_id,
            blocks=self.blocks,
            edges=self.edges,
            annotations=self.annotations,
            resources=self.resources,
            diagnostics=self.diagnostics,
        )

    def _document_block(self, document_id: str) -> None:
        self._emit_block(
            block_type=BlockType.DOCUMENT,
            start_line=1,
            end_line=len(self.lines),
            raw_content=self.text,
            ast_path=["document"],
            heading_path=[],
            meta={"document_id": document_id},
        )

    def _walk(self, node: Node, depth: int) -> None:
        if depth > self.max_depth:
            raise CompileLimitError(
                ErrorCode.COMPILE_LIMIT,
                f"markdown nesting exceeds limit {self.max_depth} in {self.file_path}",
            )
        token = node.token
        block_type = _block_type(token.type)
        if block_type is None:
            if token.type not in STRUCTURAL_TOKEN_TYPES and not token.type.endswith("_close"):
                line_range = _token_line_range(token)
                start_line = line_range[0] if line_range else 1
                end_line = line_range[1] if line_range else len(self.lines)
                raw = _slice_lines(self.lines, start_line, end_line)
                self._emit_block(
                    block_type=BlockType.UNKNOWN_BLOCK,
                    start_line=start_line,
                    end_line=end_line,
                    raw_content=raw,
                    ast_path=self._ast_path(node),
                    heading_path=self.heading_stack.path(),
                    meta={"token_type": token.type},
                )
                self.diagnostics.append(
                    CompileDiagnostic(
                        document_id=self.document_id,
                        block_id=self.blocks[-1].snapshot_block_id if self.blocks else None,
                        level=DiagnosticLevel.REVIEW_REQUIRED,
                        code="unknown-extension",
                        message=f"markdown extension token {token.type!r} could not be fully "
                        "interpreted; raw content preserved",
                        line_no=start_line,
                        meta={"token_type": token.type},
                    )
                )
            for child in node.children:
                self._walk(child, depth + 1)
            return  # structural container token (e.g. document/thead/tbody)

        line_range = _token_line_range(token)
        start_line = line_range[0] if line_range else 1
        end_line = line_range[1] if line_range else len(self.lines)
        raw = _slice_lines(self.lines, start_line, end_line)

        if block_type is BlockType.HEADING:
            level = _heading_level(token)
            text = _heading_text(node)
            self.heading_stack.push(level, text)
            self._emit_block(
                block_type=BlockType.HEADING,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                meta={"level": level, "text": text},
                language=None,
            )
            self._emit_section_block(text=text, level=level, start_line=start_line, end_line=end_line)
            self._emit_inline_blocks_for(node, start_line, end_line)
        elif block_type is BlockType.LIST:
            ordered = token.type == "ordered_list_open"
            self._emit_block(
                block_type=BlockType.LIST,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                meta={"ordered": ordered, "start": token.attrGet("start")},
            )
            for child in node.children:
                self._walk(child, depth + 1)
        elif block_type is BlockType.TABLE:
            rows = _table_cells(node)
            align: list[str] = []
            if start_line + 1 <= end_line and len(self.lines) >= start_line:
                align = _alignment_from_delimiter(self.lines[start_line])
            self._emit_block(
                block_type=BlockType.TABLE,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                meta={"rows": rows, "align": align},
            )
            for row_index, row in enumerate(rows):
                row_start = start_line + row_index if len(rows) > 1 else start_line
                self._emit_block(
                    block_type=BlockType.TABLE_ROW,
                    start_line=row_start,
                    end_line=row_start,
                    raw_content=" | ".join(row),
                    ast_path=self._ast_path(node) + [f"row:{row_index}"],
                    heading_path=self.heading_stack.path(),
                    meta={"cells": row, "row_index": row_index},
                )
        elif block_type is BlockType.CODE_BLOCK:
            language = _code_language(token)
            self._emit_block(
                block_type=BlockType.CODE_BLOCK,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                language=language,
                meta={
                    "fence": token.markup if getattr(token, "markup", None) else "indented",
                    "fence_length": len(token.markup) if getattr(token, "markup", None) else 0,
                    "info": token.info or "",
                    "suspected_executable": language.lower() in EXECUTABLE_LANGUAGES,
                    "from_experiment": self.from_experiment,
                },
            )
        elif block_type is BlockType.QUOTE:
            self._emit_block(
                block_type=BlockType.QUOTE,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                meta={},
            )
            for child in node.children:
                self._walk(child, depth + 1)
        else:
            self._emit_block(
                block_type=block_type,
                start_line=start_line,
                end_line=end_line,
                raw_content=raw,
                ast_path=self._ast_path(node),
                heading_path=self.heading_stack.path(),
                meta=_default_meta(token),
            )
            self._emit_inline_blocks_for(node, start_line, end_line)
            for child in node.children:
                self._walk(child, depth + 1)

    def _emit_inline_blocks_for(self, node: Node, start_line: int, end_line: int) -> None:
        """Emit LINK / IMAGE_REFERENCE blocks for inline children in source order.

        Raw content is the deterministic reconstruction of the inline markdown;
        the exact original source is preserved in the parent block and in
        source_resources.referenced_raw.
        """

        inline_tokens: list[Any] = [
            child.token for child in node.children if child.token.type == "inline"
        ]
        for inline in inline_tokens:
            children = inline.children or []
            index = 0
            while index < len(children):
                token = children[index]
                if token.type == "image":
                    src = token.attrGet("src") or ""
                    alt = token.content or ""
                    self._emit_inline_block(
                        BlockType.IMAGE_REFERENCE,
                        f"![{alt}]({src})",
                        src,
                        alt,
                        start_line,
                        end_line,
                    )
                elif token.type == "link_open":
                    href = token.attrGet("href") or ""
                    text_parts: list[str] = []
                    cursor = index + 1
                    while cursor < len(children) and children[cursor].type != "link_close":
                        child = children[cursor]
                        text_parts.append(child.content if child.type != "softbreak" else " ")
                        cursor += 1
                    text = "".join(text_parts)
                    self._emit_inline_block(
                        BlockType.LINK,
                        f"[{text}]({href})",
                        href,
                        text,
                        start_line,
                        end_line,
                    )
                    index = cursor
                index += 1

    def _emit_inline_block(
        self,
        block_type: BlockType,
        raw: str,
        target: str,
        label: str,
        start_line: int,
        end_line: int,
    ) -> None:
        if self.ordinal >= self.max_blocks:
            raise CompileLimitError(
                ErrorCode.COMPILE_LIMIT,
                f"block count exceeds limit {self.max_blocks} in {self.file_path}",
            )
        ordinal = self.ordinal
        self.ordinal += 1
        normalized = raw
        location = location_for_line_range(self.lines, start_line, end_line)
        heading_path = self.heading_stack.path()
        block_id = snapshot_block_id(
            self.snapshot.commit_sha, self.file_path, heading_path, ordinal
        )
        logical = self._logical_id(block_type, heading_path, normalized)
        block = SourceBlock(
            snapshot_block_id=block_id,
            snapshot_id=self.snapshot.snapshot_id,
            document_id=self.document_id,
            file_path=self.file_path,
            logical_block_id=logical,
            block_type=block_type,
            ordinal=ordinal,
            heading_path=heading_path,
            parent_block_id=self._current_container_id(),
            previous_block_id=None,
            next_block_id=None,
            start_line=location.start_line,
            end_line=location.end_line,
            start_col=location.start_col,
            end_col=location.end_col,
            ast_path=["document", "inline", block_type.value.lower()],
            raw_content=raw,
            normalized_content=normalized,
            raw_content_hash=_sha256(raw),
            content_hash=_sha256(normalized),
            language=None,
            meta={"target": target, "label": label},
        )
        self.blocks.append(block)

    def _emit_section_block(self, text: str, level: int, start_line: int, end_line: int) -> None:
        self._emit_block(
            block_type=BlockType.SECTION,
            start_line=start_line,
            end_line=end_line,
            raw_content=text,
            ast_path=["document", "section"],
            heading_path=self.heading_stack.path(),
            meta={"level": level, "text": text},
        )

    def _emit_block(
        self,
        *,
        block_type: BlockType,
        start_line: int,
        end_line: int,
        raw_content: str,
        ast_path: list[str],
        heading_path: list[str],
        meta: dict[str, Any],
        language: str | None = None,
    ) -> None:
        if self.ordinal >= self.max_blocks:
            raise CompileLimitError(
                ErrorCode.COMPILE_LIMIT,
                f"block count exceeds limit {self.max_blocks} in {self.file_path}",
            )
        ordinal = self.ordinal
        self.ordinal += 1
        normalized = raw_content
        location = location_for_line_range(self.lines, start_line, end_line)
        block_id = snapshot_block_id(
            self.snapshot.commit_sha, self.file_path, heading_path, ordinal
        )
        logical = self._logical_id(block_type, heading_path, normalized)
        parent_id = self._current_container_id()
        block = SourceBlock(
            snapshot_block_id=block_id,
            snapshot_id=self.snapshot.snapshot_id,
            document_id=self.document_id,
            file_path=self.file_path,
            logical_block_id=logical,
            block_type=block_type,
            ordinal=ordinal,
            heading_path=heading_path,
            parent_block_id=parent_id,
            previous_block_id=None,
            next_block_id=None,
            start_line=location.start_line,
            end_line=location.end_line,
            start_col=location.start_col,
            end_col=location.end_col,
            ast_path=ast_path,
            raw_content=raw_content,
            normalized_content=normalized,
            raw_content_hash=_sha256(raw_content),
            content_hash=_sha256(normalized),
            language=language,
            meta=meta,
        )
        self.blocks.append(block)
        if parent_id and parent_id != block_id:
            self.edges.append(BlockEdge(from_block_id=parent_id, to_block_id=block_id, edge_type=EdgeType.PARENT))
        if block_type in (
            BlockType.LIST,
            BlockType.LIST_ITEM,
            BlockType.TABLE,
            BlockType.QUOTE,
            BlockType.SECTION,
            BlockType.DOCUMENT,
        ):
            self._container_stack.append(block_id)

    def _logical_id(self, block_type: BlockType, heading_path: list[str], normalized: str) -> str:
        key = (self.file_path, heading_hash(heading_path), block_type.value)
        occurrence = self._logical_occurrences.get(key, 0)
        self._logical_occurrences[key] = occurrence + 1
        return logical_block_id(self.file_path, heading_path, block_type.value, normalized, occurrence)

    def _current_container_id(self) -> str | None:
        if self._container_stack:
            return self._container_stack[-1]
        return None

    def _link_previous_next(self) -> None:
        for index in range(len(self.blocks) - 1):
            self.blocks[index] = replace(
                self.blocks[index], next_block_id=self.blocks[index + 1].snapshot_block_id
            )
            self.blocks[index + 1] = replace(
                self.blocks[index + 1], previous_block_id=self.blocks[index].snapshot_block_id
            )
            self.edges.append(
                BlockEdge(
                    from_block_id=self.blocks[index].snapshot_block_id,
                    to_block_id=self.blocks[index + 1].snapshot_block_id,
                    edge_type=EdgeType.NEXT,
                )
            )

    def _ast_path(self, node: Node) -> list[str]:
        path: list[str] = []
        current: Node | None = node
        while current is not None and current.token.type != "document":
            path.append(current.token.type)
            current = current.parent
        path.append("document")
        path.reverse()
        return path

    def _emit_inline_resources(self) -> None:
        for node in self._all_inline_nodes():
            for kind, target, alt in _collect_inline_refs(node, []):
                owner = self._block_for_lines(node)
                if owner is None:
                    continue
                self.resources.append(
                    SourceResource(
                        referenced_by_block_id=owner.snapshot_block_id,
                        resource_path=target,
                        kind=kind,
                        target_type="UNRESOLVED",
                        exists=False,
                        inside_snapshot=False,
                        is_remote=target.startswith(("http://", "https://", "//", "data:")),
                        referenced_raw=alt or target,
                        meta={},
                    )
                )

    def _all_inline_nodes(self) -> list[Node]:
        result: list[Node] = []

        def walk(node: Node) -> None:
            if node.token.type == "inline":
                result.append(node)
            for child in node.children:
                walk(child)

        if self._tree is not None:
            walk(self._tree.root)
        return result

    def _block_for_lines(self, node: Node) -> SourceBlock | None:
        mapping = getattr(node.token, "map", None)
        line = mapping[0] + 1 if mapping else None
        if line is None:
            return None
        candidates = [block for block in self.blocks if block.start_line <= line <= block.end_line]
        return candidates[-1] if candidates else None
def _block_type(token_type: str) -> BlockType | None:
    mapping = {
        "heading_open": BlockType.HEADING,
        "paragraph_open": BlockType.PARAGRAPH,
        "bullet_list_open": BlockType.LIST,
        "ordered_list_open": BlockType.LIST,
        "list_item_open": BlockType.LIST_ITEM,
        "blockquote_open": BlockType.QUOTE,
        "fence": BlockType.CODE_BLOCK,
        "code_block": BlockType.CODE_BLOCK,
        "table_open": BlockType.TABLE,
        "tr_open": BlockType.TABLE_ROW,
        "html_block": BlockType.HTML_BLOCK,
        "hr": BlockType.OTHER,
        "footnote_open": BlockType.FOOTNOTE,
        "math_block": BlockType.FORMULA,
        "front_matter": BlockType.FRONT_MATTER,
    }
    if token_type in mapping:
        return mapping[token_type]
    return None


def _heading_level(token: Any) -> int:
    tag = getattr(token, "tag", "h1")
    match = re.match(r"h(\d)", tag)
    return int(match.group(1)) if match else 1


def _code_language(token: Any) -> str:
    info = (getattr(token, "info", "") or "").strip()
    return info.split()[0] if info else ""


def _default_meta(token: Any) -> dict[str, Any]:
    meta: dict[str, Any] = {"token_type": token.type}
    if getattr(token, "markup", None):
        meta["markup"] = token.markup
    return meta
