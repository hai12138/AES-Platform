"""Cross-platform knowledge id slug normalization."""

from __future__ import annotations

from aes_knowledge.atomizer import knowledge_id


def test_knowledge_id_slug_handles_colon_snapshot_ids() -> None:
    snapshot = "ai-agent-book:" + "a" * 40
    atom_id = knowledge_id(snapshot, "b" * 64)
    assert ":" not in atom_id
    assert "\\" not in atom_id
    assert atom_id.startswith("KA-ai-agent-book-")


def test_knowledge_id_is_case_and_separator_stable() -> None:
    left = knowledge_id("AI-Agent-Book:" + "a" * 40, "b" * 64)
    right = knowledge_id("ai-agent-book:" + "a" * 40, "b" * 64)
    assert left == right
