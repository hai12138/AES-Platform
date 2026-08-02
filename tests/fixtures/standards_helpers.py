"""Shared S6 standards test helpers (full stack: mirror -> knowledge -> experiment)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from aes_book.compiler import BookCompiler
from aes_book.fixtures.git_repo import GitFixtureBuilder, APACHE_LICENSE_TEXT
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_experiments.evidence import ExperimentEvidence
from aes_experiments.model import GateDefinition, GateType
from aes_experiments.service import ExperimentService
from aes_experiments.storage.repository import ExperimentRepository
from aes_knowledge.atomizer import KnowledgeAtomizer
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_standards.evidence import StandardsEvidence
from aes_standards.service import StandardsService
from aes_standards.storage.repository import StandardsRepository
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


def standards_corpus() -> dict[str, str]:
    return {
        "LICENSE": APACHE_LICENSE_TEXT,
        "book/chapter1.md": (
            "# 第 1 章\n\n## 1.1 上下文窗口\n\n"
            "**上下文窗口**是指 Agent 单次决策可用的信息总量，是稀缺资源。\n\n"
            "Agent 开发应当遵循最小上下文原则。\n"
        ),
        "book/chapter2.md": (
            "# 第 2 章\n\n## 2.1 约束\n\n"
            "不得无限拼接历史；必须限制上下文窗口大小。\n\n"
            "## 2.2 指标\n\n指标：任务成功率（公式：成功数/总数）。\n"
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


class FakeCandidateProvider:
    """Deterministic model-assisted candidate provider (never sets level/status)."""

    name = "fake-candidate-provider"

    def __init__(self, *, mode: str = "valid") -> None:
        self.mode = mode
        self.calls = 0

    def generate_candidates(
        self, atom: dict[str, Any], *, context: dict[str, Any]
    ) -> list[dict[str, Any]]:
        self.calls += 1
        if self.mode == "unavailable":
            raise RuntimeError("provider unavailable")
        if self.mode == "invalid":
            return [{"summary": 123, "not_allowed": "x"}]
        return [
            {
                "summary": "模型辅助摘要",
                "description": "模型辅助描述",
                "applies_to": "tool-agent",
                "requirement": "模型辅助需求文本",
                "confidence": 0.9,
                "model_name": "fake-model",
            }
        ]


def build_standards_harness(
    tmp_path: Path,
    *,
    corpus: dict[str, str] | None = None,
    provider: FakeCandidateProvider | None = None,
    home: Path | None = None,
    run_experiment: bool = True,
) -> dict:
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    for rel_path, content in (corpus or standards_corpus()).items():
        fixture.write(rel_path, content)
    fixture.commit("s6 corpus")

    sources_root = tmp_path / "sources"
    experiments_root = tmp_path / "experiments"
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

    experiment_repository = ExperimentRepository(handle)
    experiment_evidence = ExperimentEvidence(handle)
    experiment_service = ExperimentService(
        repository=experiment_repository,
        compiler_repository=compiler_repository,
        source_repository=source_repository,
        evidence=experiment_evidence,
        experiments_root=experiments_root,
        sources_root=sources_root,
    )
    experiment_service.discover(compile_result.run.run_id)
    candidates = experiment_service.candidates(compile_run_id=compile_result.run.run_id)
    candidate = next(
        (item for item in candidates if item["experiment_number"] == "4-1"),
        candidates[0] if candidates else None,
    )
    result_status = None
    if candidate is not None and run_experiment:
        registered = experiment_service.register(
            candidate["candidate_id"],
            reason="standards fixture",
            experiment_type="DETERMINISTIC_UNIT",
            run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
            fixtures=["chapter4/experiments/e1/run_ok.py"],
            gates=[
                GateDefinition(
                    gate_id="gate-1",
                    description="recovery >= 0.8",
                    gate_type=GateType.THRESHOLD,
                    metric_id="recovery_rate",
                    expected=0.8,
                    operator=">=",
                )
            ],
        )
        experiment_service.prepare(registered["experiment_id"])
        run = experiment_service.run(registered["experiment_id"])
        result = experiment_service.result(run["run_id"])
        result_status = result["status"]

    standards_repository = StandardsRepository(handle)
    standards_evidence = StandardsEvidence(handle)
    standards_service = StandardsService(
        repository=standards_repository,
        evidence=standards_evidence,
        model_provider=provider,
    )
    return {
        "fixture": fixture,
        "mirror": mirror,
        "compiler": compiler,
        "compiler_repository": compiler_repository,
        "knowledge_repository": knowledge_repository,
        "atomizer": atomizer,
        "atomize_run": atomize_result.run.run_id,
        "experiment_repository": experiment_repository,
        "experiment_service": experiment_service,
        "experiment_result_status": result_status,
        "standards_repository": standards_repository,
        "standards_service": standards_service,
        "source_repository": source_repository,
        "handle": handle,
        "snapshot": snapshot,
        "compile_run": compile_result.run.run_id,
        "definition": definition,
        "sources_root": sources_root,
    }
