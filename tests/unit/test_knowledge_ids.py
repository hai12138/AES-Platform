"""Knowledge atom id determinism."""

from __future__ import annotations

import re

from aes_knowledge.atomizer import knowledge_id

ID_RE = re.compile(r"^KA-([a-z0-9]+-)*[a-z0-9]+$")


def test_knowledge_id_matches_frozen_pattern() -> None:
    atom_id = knowledge_id("ai-agent-book:" + "a" * 40, "b" * 64)
    assert ID_RE.match(atom_id)
    assert atom_id.endswith(("b" * 12))


def test_knowledge_id_is_deterministic() -> None:
    snapshot = "ai-agent-book:" + "a" * 40
    assert knowledge_id(snapshot, "b" * 64) == knowledge_id(snapshot, "b" * 64)
    assert knowledge_id(snapshot, "b" * 64) != knowledge_id(snapshot, "c" * 64)
