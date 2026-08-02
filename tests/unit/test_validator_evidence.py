"""S8 evidence collection and redaction tests."""

from __future__ import annotations

from aes_validator.evidence import EvidenceCollector
from aes_validator.model.enums import EvidenceType
from aes_validator.util import find_secrets, redact, stable_hash


def test_evidence_fields_and_hash() -> None:
    collector = EvidenceCollector()
    evidence = collector.text_match(
        file="agent.py",
        text="requests.get('https://x', timeout=30)",
        pattern="timeout",
        line=3,
        project_id="PRJ-X",
    )
    assert evidence.evidence_type == EvidenceType.TEXT_MATCH
    assert evidence.location == {"line": 3}
    assert evidence.file == "agent.py"
    assert len(evidence.content_hash) == 64
    assert evidence.evidence_id


def test_evidence_hash_changes_with_content() -> None:
    collector = EvidenceCollector()
    first = collector.text_match(
        file="a.py", text="x", pattern="x", line=1, project_id="P"
    )
    second = collector.text_match(
        file="a.py", text="y", pattern="x", line=1, project_id="P"
    )
    assert first.content_hash != second.content_hash


def test_secret_redaction() -> None:
    assert redact("sk-abcdefghijklmnopqrstuvwx") == "***"
    assert "sk-" not in redact("sk-abcdefghijklmnopqrstuvwx")


def test_find_secrets_redacts_values() -> None:
    text = "API_KEY = 'sk-abcdefghijklmnopqrstuvwx'\npassword=supersecret123\n"
    hits = find_secrets(text, limit=3)
    assert hits
    for _line, kind, excerpt in hits:
        assert "abcdefgh" not in excerpt
        assert "supersecret" not in excerpt
        assert kind in {"inline-secret"}


def test_excerpt_length_limited() -> None:
    collector = EvidenceCollector()
    evidence = collector.text_match(
        file="a.py",
        text="x" * 5000,
        pattern="x",
        line=1,
        project_id="P",
        limit=200,
    )
    assert len(evidence.excerpt) <= 200


def test_stable_hash_deterministic() -> None:
    assert stable_hash("a", "b") == stable_hash("a", "b")
    assert stable_hash("a", "b") != stable_hash("a", "c")
