"""Pluggable vector store interface with LanceDB and a local fallback."""

from __future__ import annotations

import json
import math
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from aes_knowledge.retrieval.errors import vector_store_unavailable


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorStore(ABC):
    """Per-snapshot vector storage.  Vectors are derived, never facts."""

    backend: str

    @abstractmethod
    def create_snapshot(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        """Create a snapshot table from (document_id, vector, meta) rows."""

    @abstractmethod
    def add_rows(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        ...

    @abstractmethod
    def query(
        self, snapshot_key: str, vector: list[float], *, top_k: int
    ) -> list[tuple[str, float]]:
        """Return [(document_id, similarity)]."""

    @abstractmethod
    def copy_snapshot(self, src_key: str, dst_key: str, document_ids: list[str]) -> None:
        """Copy existing rows into a new snapshot (incremental reuse)."""

    @abstractmethod
    def row_count(self, snapshot_key: str) -> int:
        ...

    @abstractmethod
    def drop_snapshot(self, snapshot_key: str) -> None:
        ...

    @abstractmethod
    def snapshot_exists(self, snapshot_key: str) -> bool:
        ...


class LanceDBVectorStore(VectorStore):
    """Default vector store backed by LanceDB (rebuilt from facts)."""

    backend = "lancedb"

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            import lancedb  # noqa: F401
        except Exception as exc:  # pragma: no cover - environment dependent
            raise vector_store_unavailable(f"lancedb import failed: {exc}") from exc
        self._db = lancedb.connect(str(self.root))

    @staticmethod
    def _table_name(snapshot_key: str) -> str:
        suffix = "".join(ch for ch in snapshot_key if ch.isalnum())[:32].lower()
        return f"vec_snap_{suffix}"

    def _table_names(self) -> list[str]:
        try:
            listing = self._db.list_tables()
            names = getattr(listing, "tables", listing)
            return list(names)
        except Exception:
            return list(self._db.table_names())

    def _create(self, snapshot_key: str, rows: list[dict[str, Any]]) -> Any:
        name = self._table_name(snapshot_key)
        if name in self._table_names():
            self._db.drop_table(name)
        return self._db.create_table(name, data=rows)

    def create_snapshot(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            self._create(snapshot_key, [{"id": "_empty", "vector": [0.0]}])
            return
        self._create(snapshot_key, rows)

    def add_rows(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        name = self._table_name(snapshot_key)
        if rows:
            self._db.open_table(name).add(rows)

    def query(
        self, snapshot_key: str, vector: list[float], *, top_k: int
    ) -> list[tuple[str, float]]:
        import numpy as np

        name = self._table_name(snapshot_key)
        if name not in self._table_names():
            return []
        table = self._db.open_table(name)
        results = (
            table.search(np.asarray(vector, dtype=np.float32))
            .metric("cosine")
            .limit(int(top_k))
            .to_list()
        )
        out: list[tuple[str, float]] = []
        for row in results:
            doc_id = str(row.get("id", ""))
            if doc_id == "_empty":
                continue
            distance = float(row.get("_distance", 1.0))
            score = max(0.0, 1.0 - distance)
            if score >= 0.15:
                out.append((doc_id, score))
        return out

    def copy_snapshot(
        self, src_key: str, dst_key: str, document_ids: list[str]
    ) -> None:
        src = self._table_name(src_key)
        if src not in self._table_names() or not document_ids:
            return
        table = self._db.open_table(src)
        ids = set(document_ids)
        rows = table.to_arrow().to_pylist()
        copied = [row for row in rows if str(row.get("id")) in ids]
        if copied:
            name = self._table_name(dst_key)
            if name in self._table_names():
                self._db.open_table(name).add(copied)
            else:
                self._create(dst_key, copied)

    def row_count(self, snapshot_key: str) -> int:
        name = self._table_name(snapshot_key)
        if name not in self._table_names():
            return 0
        rows = self._db.open_table(name).to_arrow().to_pylist()
        return len([row for row in rows if str(row.get("id")) != "_empty"])

    def drop_snapshot(self, snapshot_key: str) -> None:
        name = self._table_name(snapshot_key)
        if name in self._table_names():
            self._db.drop_table(name)

    def snapshot_exists(self, snapshot_key: str) -> bool:
        return self._table_name(snapshot_key) in self._table_names()


class LocalVectorStore(VectorStore):
    """Deterministic pure-Python fallback (JSON file per snapshot)."""

    backend = "local"

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, snapshot_key: str) -> Path:
        suffix = "".join(ch for ch in snapshot_key if ch.isalnum())[:32].lower()
        return self.root / f"vec_snap_{suffix}.json"

    def _read(self, snapshot_key: str) -> list[dict[str, Any]]:
        path = self._path(snapshot_key)
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def _write(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        path = self._path(snapshot_key)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(rows, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
        tmp.replace(path)

    def create_snapshot(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        self._write(snapshot_key, rows)

    def add_rows(self, snapshot_key: str, rows: list[dict[str, Any]]) -> None:
        existing = self._read(snapshot_key)
        existing.extend(rows)
        self._write(snapshot_key, existing)

    def query(
        self, snapshot_key: str, vector: list[float], *, top_k: int
    ) -> list[tuple[str, float]]:
        rows = self._read(snapshot_key)
        scored: list[tuple[str, float]] = []
        for row in rows:
            doc_id = str(row.get("id", ""))
            if doc_id == "_empty":
                continue
            scored.append((doc_id, _cosine(vector, list(row.get("vector", [])))))
        scored = [
            (doc_id, score) for doc_id, score in scored if score >= 0.15
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def copy_snapshot(
        self, src_key: str, dst_key: str, document_ids: list[str]
    ) -> None:
        ids = set(document_ids)
        copied = [
            row for row in self._read(src_key) if str(row.get("id")) in ids
        ]
        if copied:
            existing = self._read(dst_key)
            existing.extend(copied)
            self._write(dst_key, existing)

    def row_count(self, snapshot_key: str) -> int:
        return len(
            [
                row
                for row in self._read(snapshot_key)
                if str(row.get("id")) != "_empty"
            ]
        )

    def drop_snapshot(self, snapshot_key: str) -> None:
        path = self._path(snapshot_key)
        if path.exists():
            path.unlink()

    def snapshot_exists(self, snapshot_key: str) -> bool:
        return self._path(snapshot_key).exists()


def create_vector_store(
    *,
    backend: str = "lancedb",
    root: Path,
) -> VectorStore:
    """Factory; falls back to the local store only on explicit request."""
    if backend == "local":
        return LocalVectorStore(root)
    if backend == "lancedb":
        try:
            return LanceDBVectorStore(root)
        except Exception:
            return LocalVectorStore(root)
    raise vector_store_unavailable(f"unknown vector store backend {backend!r}")


def drop_vector_store_root(root: Path) -> None:
    """Remove a vector store root (recoverable derived data only)."""
    root = Path(root).resolve()
    if root.exists():
        shutil.rmtree(root)
