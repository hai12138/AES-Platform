"""S7 local vector store tests (offline fallback)."""

from __future__ import annotations

from pathlib import Path

from aes_knowledge.retrieval.embedding import DeterministicEmbeddingProvider
from aes_knowledge.retrieval.vector import LocalVectorStore, _cosine


def test_local_store_roundtrip_and_threshold(tmp_path: Path) -> None:
    store = LocalVectorStore(tmp_path / "vec")
    provider = DeterministicEmbeddingProvider()
    vector = provider.embed_query("外部工具超时")
    store.create_snapshot(
        "SNAP-A",
        [
            {"id": "d1", "vector": vector},
            {"id": "d2", "vector": provider.embed_query("量子隧穿")},
        ],
    )
    results = store.query("SNAP-A", vector, top_k=5)
    assert results[0][0] == "d1"
    assert results[0][1] == 1.0
    assert all(score >= 0.15 for _doc_id, score in results)
    assert store.row_count("SNAP-A") == 2
    assert store.snapshot_exists("SNAP-A")


def test_local_store_copy_and_drop(tmp_path: Path) -> None:
    store = LocalVectorStore(tmp_path / "vec")
    provider = DeterministicEmbeddingProvider()
    vector = provider.embed_query("工具")
    store.create_snapshot("SNAP-A", [{"id": "d1", "vector": vector}])
    store.copy_snapshot("SNAP-A", "SNAP-B", ["d1"])
    assert store.row_count("SNAP-B") == 1
    store.drop_snapshot("SNAP-A")
    assert not store.snapshot_exists("SNAP-A")
    assert store.snapshot_exists("SNAP-B")


def test_cosine_normalization() -> None:
    assert _cosine([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert _cosine([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert _cosine([], []) == 0.0
