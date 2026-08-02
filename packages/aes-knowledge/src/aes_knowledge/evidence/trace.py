"""Traceability queries: Atom -> Block -> File -> Snapshot."""

from __future__ import annotations

from typing import Any

from aes_knowledge.storage.repository import KnowledgeRepository
from aes_book.storage.compiler_repository import CompilerRepository


class TraceService:
    def __init__(
        self,
        knowledge_repository: KnowledgeRepository,
        compiler_repository: CompilerRepository,
    ) -> None:
        self.knowledge = knowledge_repository
        self.compiler = compiler_repository

    def trace(self, atom_id: str) -> dict[str, Any]:
        atom = self.knowledge.get_atom(atom_id)
        if atom is None:
            return {"atom_id": atom_id, "found": False}
        sources = self.knowledge.atom_sources(atom_id)
        block_chain: list[dict[str, Any]] = []
        for source in sources:
            block = self.compiler.get_block(source["source_block_id"])
            if block is None:
                block_chain.append({"block_id": source["source_block_id"], "found": False})
                continue
            block_chain.append(
                {
                    "block_id": block.snapshot_block_id,
                    "file_path": block.file_path,
                    "start_line": block.start_line,
                    "end_line": block.end_line,
                    "source_location": f"{block.file_path}:{block.start_line}-{block.end_line}",
                    "snapshot_id": block.snapshot_id,
                    "commit_sha": block.snapshot_id.split(":")[-1] if ":" in block.snapshot_id else "",
                }
            )
        return {
            "atom_id": atom_id,
            "found": True,
            "title": atom.title,
            "type": atom.atom_type.value,
            "review_status": atom.review_status.value,
            "source_blocks": block_chain,
            "traceable": all(item.get("found", True) for item in block_chain) and bool(block_chain),
        }

    def atoms_for_block(self, block_id: str) -> list[dict[str, Any]]:
        return [
            {
                "atom_id": atom.knowledge_id,
                "title": atom.title,
                "type": atom.atom_type.value,
                "review_status": atom.review_status.value,
            }
            for atom in self.knowledge.atoms_for_block(block_id)
        ]

    def atoms_for_compile_run(self, compile_run_id: str) -> list[dict[str, Any]]:
        from aes_knowledge.storage.repository import _atom_from_model
        from aes_knowledge.storage.models import AtomizationRunModel, KnowledgeAtomModel
        from sqlalchemy import select

        with self.knowledge.handle.session() as session:
            rows = session.scalars(
                select(KnowledgeAtomModel)
                .join(AtomizationRunModel, AtomizationRunModel.id == KnowledgeAtomModel.run_id)
                .where(AtomizationRunModel.compile_run_id == compile_run_id)
            ).all()
            return [
                {
                    "atom_id": atom.knowledge_id,
                    "title": atom.title,
                    "type": atom.atom_type.value,
                    "review_status": atom.review_status.value,
                }
                for atom in (_atom_from_model(row) for row in rows)
            ]
