"""SQLite FTS5 sparse index: one virtual table per immutable snapshot."""

from __future__ import annotations

from typing import Any

from sqlalchemy import text

from aes_knowledge.retrieval.model.types import DocumentProjection
from aes_knowledge.retrieval.tokenizer import build_fts_match, fts_text
from aes_knowledge.retrieval.version import TOKENIZER_VERSION
from aes_storage.engine import StorageHandle


def fts_table_name(snapshot_key: str) -> str:
    """Valid SQLite identifier derived from the snapshot key."""
    suffix = "".join(ch for ch in snapshot_key if ch.isalnum())[:32].lower()
    return f"fts_snap_{suffix}"


class FtsIndexManager:
    """Create/populate/query per-snapshot FTS5 tables."""

    COLUMNS = (
        "title",
        "heading_path",
        "body",
        "summary",
        "keywords",
        "category",
        "document_id UNINDEXED",
        "document_type UNINDEXED",
        "status UNINDEXED",
        "authority_level UNINDEXED",
    )

    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def table_name(self, snapshot_key: str) -> str:
        return fts_table_name(snapshot_key)

    def create_table(self, snapshot_key: str) -> str:
        name = self.table_name(snapshot_key)
        with self.handle.engine.connect() as connection:
            connection.execute(
                text(
                    f"CREATE VIRTUAL TABLE {name} USING fts5("
                    + ", ".join(self.COLUMNS)
                    + ")"
                )
            )
            connection.commit()
        return name

    def table_exists(self, snapshot_key: str) -> bool:
        name = self.table_name(snapshot_key)
        with self.handle.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name=:name"
                ),
                {"name": name},
            ).first()
            return row is not None

    def insert_document(self, snapshot_key: str, doc: DocumentProjection) -> None:
        name = self.table_name(snapshot_key)
        with self.handle.engine.connect() as connection:
            connection.execute(
                text(
                    f"INSERT INTO {name} "
                    "(title, heading_path, body, summary, keywords, category, "
                    "document_id, document_type, status, authority_level) "
                    "VALUES (:title, :heading, :body, :summary, :keywords, "
                    ":category, :doc_id, :doc_type, :status, :authority)"
                ),
                {
                    "title": fts_text(doc.title),
                    "heading": fts_text(doc.heading_path),
                    "body": fts_text(doc.body),
                    "summary": fts_text(doc.summary),
                    "keywords": fts_text(" ".join(doc.keywords)),
                    "category": fts_text(doc.category),
                    "doc_id": doc.document_id,
                    "doc_type": doc.document_type.value,
                    "status": doc.status,
                    "authority": doc.authority_level.value,
                },
            )
            connection.commit()

    def copy_rows(self, src_key: str, dst_key: str) -> int:
        """Copy all rows from a previous snapshot's FTS table (incremental)."""
        src = self.table_name(src_key)
        dst = self.table_name(dst_key)
        with self.handle.engine.connect() as connection:
            connection.execute(text(f"INSERT INTO {dst} SELECT * FROM {src}"))
            connection.commit()
            count = connection.execute(
                text(f"SELECT COUNT(*) FROM {dst}")
            ).scalar_one()
            return int(count)

    def search(
        self,
        snapshot_key: str,
        query: str,
        *,
        limit: int,
        prefix_last: bool = True,
    ) -> list[tuple[str, float]]:
        """BM25 search with title/heading-weighted scoring."""
        match_expr = build_fts_match(query, prefix_last=prefix_last)
        if not match_expr:
            return []
        name = self.table_name(snapshot_key)
        # Column weights: title 5, heading 3, body 1, summary 2, keywords 2, category 1.
        sql = (
            f"SELECT document_id, bm25({name}, 5.0, 3.0, 1.0, 2.0, 2.0, 1.0, "
            "0.0, 0.0, 0.0, 0.0) AS score "
            f"FROM {name} WHERE {name} MATCH :match ORDER BY score LIMIT :limit"
        )
        with self.handle.engine.connect() as connection:
            rows = connection.execute(
                text(sql), {"match": match_expr, "limit": int(limit)}
            ).all()
            return [(row[0], float(row[1])) for row in rows]

    def row_count(self, snapshot_key: str) -> int:
        name = self.table_name(snapshot_key)
        with self.handle.engine.connect() as connection:
            return int(
                connection.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar_one()
            )

    def drop_table(self, snapshot_key: str) -> None:
        name = self.table_name(snapshot_key)
        with self.handle.engine.connect() as connection:
            connection.execute(text(f"DROP TABLE IF EXISTS {name}"))
            connection.commit()


def fts_content_hash(
    documents: list[tuple[str, str, str, str]], tokenizer_version: str
) -> str:
    """Stable hash of the FTS payload for a snapshot."""
    from aes_knowledge.retrieval.util import stable_hash

    payload = "\x1f".join(
        f"{doc_id}\x1e{title}\x1e{heading}\x1e{body}" for doc_id, title, heading, body in documents
    )
    return stable_hash(tokenizer_version, payload, length=64)
