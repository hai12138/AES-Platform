"""Context assembly: windows, section boundaries, limits, version."""

from __future__ import annotations

from aes_knowledge.context import BlockIndex, ContextAssembler, is_extractable
from aes_knowledge.version import CONTEXT_VERSION


def _block(block_id: str, document: str, ordinal: int, heading: list[str], block_type: str = "PARAGRAPH"):
    return {
        "id": block_id,
        "document_id": document,
        "block_type": block_type,
        "ordinal": ordinal,
        "heading_path": heading,
        "logical_block_id": f"L:{block_id}",
        "content_hash": f"h{block_id}",
        "raw_content": f"content-{block_id}",
        "meta": {},
    }


def _documents():
    return [
        {
            "document_id": "doc1",
            "compile_run_id": "run1",
            "snapshot_id": "snap1",
            "file_path": "book/ch1.md",
            "file_class": "BOOK_CHAPTER",
            "file_type": "markdown",
            "status": "COMPILED",
            "document_order": 1,
        }
    ]


def test_window_stays_within_section() -> None:
    blocks = [
        _block("b1", "doc1", 0, []),
        _block("b2", "doc1", 1, ["章"]),
        _block("b3", "doc1", 2, ["章"]),
        _block("b4", "doc1", 3, ["章", "节 A"]),
        _block("b5", "doc1", 4, ["章", "节 A"]),
        _block("b6", "doc1", 5, ["章", "节 B"]),
    ]
    index = BlockIndex.build(blocks, _documents())
    assembler = ContextAssembler()
    window = assembler.assemble(blocks[4], index)  # b5 in 节 A
    ids = {block["id"] for block in window.window_blocks}
    assert "b4" in ids
    assert "b5" not in ids  # primary block is separate
    assert "b6" not in ids  # different section excluded
    assert window.primary_block["id"] == "b5"
    assert window.context_version == CONTEXT_VERSION


def test_window_limits_are_respected() -> None:
    from aes_knowledge.context import AssemblyLimits

    blocks = [_block(f"b{i}", "doc1", i, ["章"]) for i in range(30)]
    index = BlockIndex.build(blocks, _documents())
    assembler = ContextAssembler(AssemblyLimits(max_blocks=6, max_chars=100000))
    window = assembler.assemble(blocks[15], index)
    assert len(window.window_blocks) <= 6


def test_structural_blocks_not_extractable() -> None:
    assert not is_extractable(_block("d", "doc1", 0, [], "DOCUMENT"))
    assert not is_extractable(_block("s", "doc1", 1, ["章"], "SECTION"))
    assert not is_extractable(_block("r", "doc1", 2, ["章"], "TABLE_ROW"))
    assert is_extractable(_block("p", "doc1", 3, ["章"]))
