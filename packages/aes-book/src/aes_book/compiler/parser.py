"""Markdown AST parsing via markdown-it-py (CommonMark + GFM extensions).

The parser is the primary syntax engine; regexes are never used as the main
parser. Block-level tokens carry line ranges (`map`); columns are derived by
the location layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
from mdit_py_plugins.texmath import texmath_plugin

from aes_book.compiler.errors import CompileError
from aes_core.errors import ErrorCode

PARSER_VERSION = "markdown-it-py:4.2.0|mdit-py-plugins:0.6.1|aes-normalize:1"


@dataclass
class Node:
    token: Token
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = None

    def append(self, child: "Node") -> None:
        child.parent = self
        self.children.append(child)


@dataclass
class MarkdownTree:
    root: Node
    tokens: list[Token]
    lines: list[str]


def _build_block_tree(tokens: list[Token]) -> Node:
    root = Node(token=Token("document", "", 0))
    stack: list[Node] = [root]
    for token in tokens:
        if token.type.endswith("_open"):
            node = Node(token=token)
            stack[-1].append(node)
            stack.append(node)
        elif token.type.endswith("_close"):
            if len(stack) > 1:
                stack.pop()
        else:
            stack[-1].append(Node(token=token))
    return root


class MarkdownParser:
    """Stateless deterministic parser instance (safe to reuse)."""

    VERSION = PARSER_VERSION

    def __init__(self) -> None:
        self.engine = (
            MarkdownIt("commonmark", {"html": True, "breaks": False, "linkify": False})
            .enable("table")
            .enable("strikethrough")
            .use(front_matter_plugin)
            .use(footnote_plugin)
            .use(tasklists_plugin)
            .use(texmath_plugin, delimiters="dollars")
        )

    def parse(self, text: str) -> MarkdownTree:
        try:
            tokens = self.engine.parse(text)
        except Exception as exc:  # noqa: BLE001 - parser failures are compile errors
            raise CompileError(
                ErrorCode.COMPILE_FAILED,
                f"markdown parse failed: {exc}",
                cause=exc,
            ) from exc
        return MarkdownTree(
            root=_build_block_tree(tokens),
            tokens=tokens,
            lines=text.split("\n"),
        )


def token_text(token: Token) -> str:
    return token.content if token.content is not None else ""


def inline_children_text(children: list[Token] | None) -> str:
    if not children:
        return ""
    return "".join(token.content if token.type not in ("softbreak", "hardbreak") else "\n" for token in children)
