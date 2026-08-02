"""AesServices facade: assembles the AES Application Services used by MCP tools.

The MCP layer only calls these services; it never re-implements domain logic.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Callable

from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_evaluation.runtime.adapters import (
    CommandRuntimeAdapter,
    FixtureRuntimeAdapter,
    HttpRuntimeAdapter,
    RuntimeAdapterRegistry,
)
from aes_evaluation.service import EvaluationService
from aes_evaluation.storage.repository import EvaluationRepository
from aes_experiments.evidence import ExperimentEvidence
from aes_experiments.service import ExperimentService
from aes_experiments.storage.repository import ExperimentRepository
from aes_inspector.service import InspectorService
from aes_inspector.storage.repository import InspectorRepository
from aes_knowledge.retrieval.embedding import DeterministicEmbeddingProvider
from aes_knowledge.retrieval.fts5 import FtsIndexManager
from aes_knowledge.retrieval.index import IndexManager
from aes_knowledge.retrieval.retrieval import RetrievalService, SearchOptions
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.vector import create_vector_store
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_skills.service import SkillService
from aes_skills.storage.repository import SkillRepository
from aes_standards.evidence import StandardsEvidence
from aes_standards.service import StandardsService
from aes_standards.storage.repository import StandardsRepository
from aes_storage.engine import StorageHandle
from aes_validator.audit import AuditService
from aes_validator.storage.repository import ValidatorRepository
from aes_workflows.service import WorkflowService
from aes_workflows.storage.repository import WorkflowRepository


class AesServices:
    """Lazy assembly of AES application services over one storage handle."""

    def __init__(
        self,
        handle: StorageHandle,
        *,
        skills_root: str | Path,
        workflows_root: str | Path,
        output_root: str | Path | None = None,
        vector_backend: str = "local",
        integration_backend: Any | None = None,
    ) -> None:
        self.handle = handle
        self.skills_root = Path(skills_root)
        self.workflows_root = Path(workflows_root)
        self.output_root = Path(
            output_root
            or tempfile.mkdtemp(prefix="aes-mcp-workspace-")
        )
        self.vector_backend = vector_backend
        self.integration_backend = integration_backend

        self.standards_repository = StandardsRepository(handle)
        self.standards_service = StandardsService(
            repository=self.standards_repository,
            evidence=StandardsEvidence(handle),
        )
        self.knowledge_repository = KnowledgeRepository(handle)
        self.compiler_repository = CompilerRepository(handle)
        self.source_repository = SourceRepository(handle)
        self.experiment_repository = ExperimentRepository(handle)
        self.experiment_service = ExperimentService(
            repository=self.experiment_repository,
            compiler_repository=self.compiler_repository,
            source_repository=self.source_repository,
            evidence=ExperimentEvidence(handle),
            experiments_root=Path(self.output_root) / "experiments",
            sources_root=Path(self.output_root) / "sources",
        )
        self.inspector_repository = InspectorRepository(handle)
        self.inspector_service = InspectorService(self.inspector_repository)
        self.validator_repository = ValidatorRepository(handle)
        self.audit_service = AuditService(
            standards_repository=self.standards_repository,
            validator_repository=self.validator_repository,
            inspector_repository=self.inspector_repository,
        )
        self.evaluation_repository = EvaluationRepository(handle)
        adapters = RuntimeAdapterRegistry()
        adapters.register(FixtureRuntimeAdapter())
        adapters.register(
            CommandRuntimeAdapter(
                lambda: [__import__("sys").executable, "agent.py"]
            )
        )
        adapters.register(HttpRuntimeAdapter())
        self.evaluation_service = EvaluationService(
            self.evaluation_repository, adapter_registry=adapters
        )
        self.workflow_repository = WorkflowRepository(handle)
        self.workflow_service = WorkflowService(self.workflow_repository)
        self.skill_repository = SkillRepository(handle)
        self.skill_service = SkillService(
            self.skill_repository,
            self.workflow_service,
            output_root=self.output_root,
            source_root=self.skills_root,
        )
        self.retrieval_repository = RetrievalRepository(handle)
        self.fts = FtsIndexManager(handle)
        self.embedding = DeterministicEmbeddingProvider()
        self.vector_store = create_vector_store(
            backend=self.vector_backend, root=Path(self.output_root) / "vectors"
        )
        self.retrieval_service = RetrievalService(
            self.retrieval_repository,
            self.fts,
            vector_store=self.vector_store,
            embedding_provider=self.embedding,
            block_lookup=lambda block_id: None,
        )

    def register_workflows_and_skills(self) -> dict[str, Any]:
        self.workflow_service.register_from_directory(self.workflows_root)
        self.skill_service.register_from_directory(self.skills_root)
        return {"workflows": len(self.workflow_service.list()), "skills": len(self.skill_service.list())}

    def search_knowledge(self, query: str, **kwargs: Any) -> dict[str, Any]:
        options = SearchOptions(
            top_k=int(kwargs.get("top_k", 10)),
            release=str(kwargs.get("release", "")),
            profile=str(kwargs.get("profile", "")),
            include_candidates=bool(kwargs.get("include_candidates", False)),
            mode=str(kwargs.get("mode", "hybrid")),
        )
        return self.retrieval_service.search(query, options=options, persist=False)


def default_services(
    handle: StorageHandle,
    *,
    skills_root: str | Path,
    workflows_root: str | Path,
    output_root: str | Path | None = None,
    integration_backend: Any | None = None,
) -> AesServices:
    """Build AesServices with default settings (local vector backend)."""
    return AesServices(
        handle,
        skills_root=skills_root,
        workflows_root=workflows_root,
        output_root=output_root,
        vector_backend="local",
        integration_backend=integration_backend,
    )
