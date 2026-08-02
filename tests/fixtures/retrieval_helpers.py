"""Shared S7 retrieval test helpers (full stack: mirror -> knowledge -> rules)."""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from aes_book.compiler import BookCompiler
from aes_book.fixtures.git_repo import GitFixtureBuilder, APACHE_LICENSE_TEXT
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_knowledge.atomizer import KnowledgeAtomizer
from aes_knowledge.model import ReviewStatus
from aes_knowledge.retrieval.embedding import DeterministicEmbeddingProvider
from aes_knowledge.retrieval.evaluation.dataset import load_dataset
from aes_knowledge.retrieval.fts5 import FtsIndexManager
from aes_knowledge.retrieval.index import IndexManager
from aes_knowledge.retrieval.projection import (
    KnowledgeAtomProjector,
    SourceBlockProjector,
)
from aes_knowledge.retrieval.retrieval import RetrievalService
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.vector import create_vector_store
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_standards.service import StandardsService
from aes_standards.storage.repository import StandardsRepository
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


def retrieval_corpus() -> dict[str, str]:
    return {
        "LICENSE": APACHE_LICENSE_TEXT,
        "book/chapter1.md": (
            "# 第 1 章\n\n## 1.1 上下文窗口\n\n"
            "上下文窗口是指 Agent 单次决策可用的信息总量，是稀缺资源。\n\n"
            "Agent 开发应当遵循最小上下文原则。\n"
        ),
        "book/chapter2.md": (
            "# 第 2 章 外部工具与 MCP 使用\n\n"
            "## 2.1 工具超时\n\n"
            "外部工具调用必须设置超时。timeout_seconds 参数，默认值 30 秒。\n\n"
            "不设置工具超时会导致调用无限挂起，这是常见的反模式。\n"
        ),
        "book/chapter3.md": (
            "# 第 3 章 Agent 架构\n\n## 3.1 循环终止\n\n"
            "Agent 循环必须存在终止条件。\n\n"
            "没有终止条件的 Agent 会无限运行并消耗大量成本。\n"
        ),
        "book/chapter4.md": (
            "# 第 4 章\n\n## 4.1 记忆实验\n\n### 实验 4-1\n\n"
            "实验目的：验证记忆持久化在工具调用场景下的可恢复性。\n\n"
            "评价指标：recovery_rate、latency\n\n验收门禁：恢复率不低于 0.8。\n"
        ),
        "docs/EXPERIMENT_STATUS.md": (
            "| 实验 | 目录存在 | 依赖可安装 | 可运行 | 通过 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 4-1 | 是 | 是 | 可运行 | 通过 |\n"
        ),
        "chapter4/experiments/e1/run_ok.py": (
            "import json\n"
            "json.dump({'recovery_rate': {'value': 0.92, 'unit': 'ratio'}},"
            " open('metrics.json', 'w'))\n"
        ),
    }


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def build_retrieval_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
    corpus: dict[str, str] | None = None,
    accept_atoms: bool = True,
) -> dict[str, Any]:
    """Full stack: fixture repo -> compile -> atoms -> profiles -> rules."""
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    for rel_path, content in (corpus or retrieval_corpus()).items():
        fixture.write(rel_path, content)
    fixture.commit("s7 corpus")

    sources_root = tmp_path / "sources"
    db_dir = home / "db" if home else tmp_path / "db"
    url = build_sqlite_url(db_dir / "aes.sqlite3")
    upgrade_to_head(url)
    handle: StorageHandle = open_storage(url)
    source_repository = SourceRepository(handle)
    mirror = MirrorManager(sources_root, source_repository)
    compiler_repository = CompilerRepository(handle)
    compiler = BookCompiler(
        sources_root,
        source_repository,
        compiler_repository,
        verifier=mirror.verify_snapshot,
    )
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )
    snapshot = mirror.sync(definition).snapshot
    compile_result = compiler.compile(snapshot, incremental=False, full_rebuild=False)

    knowledge_repository = KnowledgeRepository(handle)
    atomizer = KnowledgeAtomizer(
        compiler_repository, knowledge_repository, source_repository
    )
    atomize_result = atomizer.atomize(compile_result.run.run_id)
    if accept_atoms:
        atoms = knowledge_repository.list_atoms(
            status=ReviewStatus.REVIEW_REQUIRED.value
        )
        keep_required = next(
            (
                atom
                for atom in atoms
                if ("循环" in atom.statement and "终止" in atom.statement)
                or "终止条件" in atom.statement
            ),
            atoms[-1] if atoms else None,
        )
        for atom in atoms:
            if keep_required is not None and atom.knowledge_id == keep_required.knowledge_id:
                continue
            atomizer.accept(
                atom.knowledge_id, reviewer_id="fixture", reason="fixture accept"
            )

    # Profiles only (rules are inserted below with real source blocks).
    profiles_root = tmp_path / "standards-only"
    profiles_dir = profiles_root / "profiles"
    profiles_dir.mkdir(parents=True)
    for profile_file in (
        Path(__file__).resolve().parents[2] / "standards" / "profiles"
    ).glob("*.yaml"):
        shutil.copy2(profile_file, profiles_dir / profile_file.name)
    standards_repository = StandardsRepository(handle)
    from aes_standards.evidence import StandardsEvidence

    standards_service = StandardsService(
        repository=standards_repository,
        evidence=StandardsEvidence(handle),
    )
    seeded = standards_service.seed_from_directory(profiles_root)
    _seed_rules(handle, compiler_repository, compile_result.run.run_id)

    retrieval_repository = RetrievalRepository(handle)
    fts = FtsIndexManager(handle)
    vector_root = tmp_path / "vec"
    vector_store = create_vector_store(backend="local", root=vector_root)
    embedding = DeterministicEmbeddingProvider()
    block_lookup = lambda block_id: _block_dict(compiler_repository.get_block(block_id))
    retrieval = RetrievalService(
        retrieval_repository,
        fts,
        vector_store=vector_store,
        embedding_provider=embedding,
        block_lookup=block_lookup,
    )
    indexer = IndexManager(
        retrieval_repository,
        fts,
        vector_store,
        embedding,
        vector_store_root=str(vector_root),
    )
    projectors = [
        SourceBlockProjector(
            compiler_repository, source_repository=source_repository
        ),
        KnowledgeAtomProjector(knowledge_repository),
    ]
    from aes_cli.retrieval_projectors import (
        ExperimentProjector,
        ExperimentResultProjector,
        ProfileProjector,
        RuleCandidateProjector,
        StandardReleaseProjector,
        StandardRuleProjector,
    )

    projectors.extend(
        [
            ExperimentProjector(handle),
            ExperimentResultProjector(handle),
            RuleCandidateProjector(handle),
            StandardRuleProjector(handle),
            ProfileProjector(handle),
            StandardReleaseProjector(handle),
        ]
    )
    return {
        "fixture": fixture,
        "mirror": mirror,
        "compiler": compiler,
        "compiler_repository": compiler_repository,
        "source_repository": source_repository,
        "knowledge_repository": knowledge_repository,
        "atomizer": atomizer,
        "atomize_run": atomize_result.run.run_id,
        "standards_service": standards_service,
        "standards_repository": standards_repository,
        "retrieval_repository": retrieval_repository,
        "fts": fts,
        "vector_store": vector_store,
        "embedding": embedding,
        "retrieval": retrieval,
        "indexer": indexer,
        "projectors": projectors,
        "handle": handle,
        "snapshot": snapshot,
        "compile_run": compile_result.run.run_id,
        "sources_root": sources_root,
        "seeded_profiles": seeded.get("imported_profiles", 0),
    }


def _block_dict(block) -> dict[str, Any] | None:
    if block is None:
        return None
    return {
        "file_path": block.file_path,
        "start_line": block.start_line,
        "end_line": block.end_line,
        "raw_content": block.raw_content,
        "content_hash": block.content_hash,
    }


def _seed_rules(
    handle: StorageHandle,
    compiler_repository: CompilerRepository,
    run_id: str,
) -> None:
    """Insert STABLE/deprecated rules and one candidate with real sources."""
    from aes_standards.storage.models import RuleCandidateModel, StandardRuleModel

    blocks = compiler_repository.get_blocks_for_run(run_id)

    def find_block(snippet: str):
        for block in blocks:
            if snippet in block.raw_content:
                return block
        return None

    timeout_block = find_block("外部工具调用必须设置超时")
    loop_block = find_block("Agent 循环必须存在终止条件")
    timeout_source = [timeout_block.snapshot_block_id] if timeout_block else []
    loop_source = [loop_block.snapshot_block_id] if loop_block else []
    snapshot_id = blocks[0].snapshot_id if blocks else ""
    now = _now()
    rules = [
        {
            "id": "AES-500-001",
            "rule_id": "AES-500-001",
            "current_version": "1.0.0",
            "title": "外部工具必须定义超时",
            "description": "外部工具调用必须设置超时。timeout_seconds 参数，默认值 30 秒。",
            "level": "MUST",
            "status": "STABLE",
            "domain": "AES-500",
            "category": "tools",
            "scope": "tool-agent",
            "applies_to": "tool-agent",
            "requirement": "外部工具调用必须设置超时。timeout_seconds 参数，默认值 30 秒。",
            "rationale": "避免调用无限挂起；不设置超时是常见反模式。",
            "risk": "工具调用挂起阻塞 Agent。",
            "remediation": "为所有外部工具调用设置超时。",
            "verification": _dumps({"verification_type": "STATIC"}),
            "evidence_level": "E3",
            "provenance": _dumps(
                {"source_blocks": timeout_source, "source_snapshot": snapshot_id}
            ),
            "content_hash": "rule-timeout-001",
        },
        {
            "id": "AES-200-001",
            "rule_id": "AES-200-001",
            "current_version": "1.0.0",
            "title": "Agent 循环必须存在终止条件",
            "description": "Agent 循环必须存在终止条件。",
            "level": "SHOULD",
            "status": "STABLE",
            "domain": "AES-200",
            "category": "agent-architecture",
            "scope": "agent",
            "applies_to": "agent",
            "requirement": "Agent 循环必须存在终止条件。",
            "rationale": "防止无限运行消耗成本。",
            "risk": "无限循环导致成本失控。",
            "remediation": "为循环设置明确终止条件。",
            "verification": _dumps({"verification_type": "STATIC"}),
            "evidence_level": "E3",
            "provenance": _dumps(
                {"source_blocks": loop_source, "source_snapshot": snapshot_id}
            ),
            "content_hash": "rule-loop-001",
        },
        {
            "id": "AES-900-001",
            "rule_id": "AES-900-001",
            "current_version": "1.0.0",
            "title": "旧版日志格式规则（已废弃）",
            "description": "必须使用旧版日志格式。",
            "level": "SHOULD",
            "status": "DEPRECATED",
            "domain": "AES-900",
            "category": "performance",
            "scope": "",
            "applies_to": "",
            "requirement": "必须使用旧版日志格式。",
            "rationale": "历史遗留规则。",
            "risk": "",
            "remediation": "使用 AES-900-002 替代。",
            "verification": _dumps({"verification_type": "MANUAL"}),
            "evidence_level": "E1",
            "provenance": _dumps({"source_blocks": [], "source_snapshot": ""}),
            "content_hash": "rule-deprecated-001",
            "superseded_by": "AES-900-002",
            "deprecated_in": "1.1.0",
        },
    ]
    with handle.session() as session:
        for data in rules:
            row = StandardRuleModel(
                id=data["id"],
                rule_id=data["rule_id"],
                current_version=data["current_version"],
                title=data["title"],
                description=data["description"],
                level=data["level"],
                status=data["status"],
                domain=data["domain"],
                category=data["category"],
                scope=data["scope"],
                applies_to=data["applies_to"],
                requirement=data["requirement"],
                rationale=data["rationale"],
                risk=data["risk"],
                remediation=data["remediation"],
                verification=data["verification"],
                evidence_level=data["evidence_level"],
                provenance=data["provenance"],
                content_hash=data["content_hash"],
                superseded_by=data.get("superseded_by"),
                deprecated_in=data.get("deprecated_in"),
                reviewed_at=now,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
        session.add(
            RuleCandidateModel(
                id="CAND-9001",
                version=1,
                title="候选规则：循环终止建议",
                summary="建议为 Agent 循环设置显式终止计数。",
                description="为 Agent 循环设置显式终止计数，防止无限运行。",
                proposed_level="SHOULD",
                proposed_status="PROPOSED",
                category="agent-architecture",
                domain="AES-200",
                rationale="防止无限运行。",
                evidence_level="E2",
                generation_method="DETERMINISTIC",
                compiler_id="s7-fixture",
                compiler_version="0.1.0",
                review_status="REVIEW_REQUIRED",
                content_hash="cand-loop-9001",
                created_at=now,
                updated_at=now,
            )
        )


def load_and_patch_dataset(
    dataset_path: Path,
    repository: RetrievalRepository,
) -> Any:
    """Load the fixture dataset and patch atom sentinels with real doc ids."""
    dataset = load_dataset(dataset_path)
    docs = repository.list_documents()
    source_block_docs = [
        doc
        for doc in docs
        if doc["document_type"] == "SOURCE_BLOCK"
        and ("外部工具与 MCP 使用" in doc["heading_path"] or "chapter2.md" in doc.get("meta", {}).get("file_path", ""))
    ]
    source_ref = (
        f"entity:SOURCE_BLOCK:{source_block_docs[0]['entity_id']}"
        if source_block_docs
        else None
    )
    candidate_atom = next(
        (
            doc
            for doc in docs
            if doc["document_type"] == "KNOWLEDGE_ATOM"
            and doc["status"] in {"REVIEW_REQUIRED", "GENERATED"}
        ),
        None,
    )
    atom_ref = (
        f"entity:KNOWLEDGE_ATOM:{candidate_atom['entity_id']}"
        if candidate_atom
        else None
    )
    patched_cases = []
    for case in dataset.cases:
        if source_ref:
            case = _patch_refs(case, "entity:SOURCE_BLOCK:tools-chapter", source_ref)
        if atom_ref:
            case = _patch_refs(case, "entity:KNOWLEDGE_ATOM:candidate-loop", atom_ref)
        patched_cases.append(case)
    from aes_knowledge.retrieval.model.types import RetrievalDataset

    return RetrievalDataset(
        dataset_id=dataset.dataset_id,
        name=dataset.name,
        version=dataset.version,
        description=dataset.description,
        cases=patched_cases,
    )


def _patch_refs(case: Any, old_ref: str, new_ref: str) -> Any:
    from dataclasses import replace

    return replace(
        case,
        relevant_documents=[
            new_ref if ref == old_ref else ref for ref in case.relevant_documents
        ],
        forbidden_documents=[
            new_ref if ref == old_ref else ref for ref in case.forbidden_documents
        ],
        relevance_grades={
            new_ref if ref == old_ref else ref: grade
            for ref, grade in case.relevance_grades.items()
        },
    )
