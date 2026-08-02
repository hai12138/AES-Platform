"""Shared S5 experiment test helpers (full stack: fixture -> mirror -> compile)."""

from __future__ import annotations

import sys
from pathlib import Path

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
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


RUN_OK = (
    "import json\n"
    "json.dump({'recovery_rate': {'value': 0.92, 'unit': 'ratio'},"
    " 'latency': {'value': 1.2, 'unit': 's'}}, open('metrics.json', 'w'))\n"
)
RUN_GATE_FAIL = (
    "import json\n"
    "json.dump({'recovery_rate': {'value': 0.5, 'unit': 'ratio'},"
    " 'latency': {'value': 8.0, 'unit': 's'}}, open('metrics.json', 'w'))\n"
)
RUN_FAIL = "raise SystemExit(3)\n"
RUN_NO_METRICS = "print('ran without metrics')\n"
RUN_SLOW = "import time; time.sleep(30)\n"
RUN_LEAK = (
    "import os\n"
    "print(os.environ.get('AWS_SECRET_ACCESS_KEY', 'none'))\n"
    "print(os.environ.get('HTTP_PROXY', 'none'))\n"
)


def experiment_corpus() -> dict[str, str]:
    return {
        "LICENSE": APACHE_LICENSE_TEXT,
        "book/chapter1.md": "# 第 1 章\n\n## 1.1 基础\n\n正文内容。\n",
        "book/chapter4.md": (
            "# 第 4 章\n\n"
            "## 4.1 记忆实验\n\n"
            "### 实验 4-1\n\n"
            "实验目的：验证记忆持久化在工具调用场景下的可恢复性。\n\n"
            "步骤：\n"
            "1. 构造会话\n"
            "2. 执行工具调用\n"
            "3. 恢复会话并验证\n\n"
            "评价指标：recovery_rate、latency\n\n"
            "验收门禁：恢复率不低于 0.8\n\n"
            "### 实验 4-2\n\n"
            "实验目的：验证提示压缩对任务成功率的影响。\n\n"
            "验收门禁：任务成功率不低于 90%。\n"
        ),
        "book/chapter5.md": "# 第 5 章\n\n## 5.1 工具实验\n\n"
        "### 实验 5-1\n\n实验目的：验证工具调用的安全性。\n",
        "docs/EXPERIMENT_STATUS.md": (
            "| 实验 | 目录存在 | 依赖可安装 | 可运行 | 通过 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 4-1 | 是 | 是 | 可运行 | 通过 |\n"
            "| 4-2 | 是 | 不可安装 | 不可运行 | 未通过 |\n"
        ),
        "chapter4/experiments/e1/run_ok.py": RUN_OK,
        "chapter4/experiments/e1/run_gate_fail.py": RUN_GATE_FAIL,
        "chapter4/experiments/e1/run_fail.py": RUN_FAIL,
        "chapter4/experiments/e1/run_no_metrics.py": RUN_NO_METRICS,
        "chapter4/experiments/e1/run_slow.py": RUN_SLOW,
        "chapter4/experiments/e1/run_leak.py": RUN_LEAK,
    }


def build_experiment_harness(
    tmp_path: Path,
    *,
    corpus: dict[str, str] | None = None,
    home: Path | None = None,
) -> dict:
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    for rel_path, content in (corpus or experiment_corpus()).items():
        fixture.write(rel_path, content)
    fixture.commit("s5 experiment corpus")

    sources_root = tmp_path / "sources"
    experiments_root = tmp_path / "experiments"
    db_dir = home / "db" if home else tmp_path / "db"
    url = build_sqlite_url(db_dir / "aes.sqlite3")
    upgrade_to_head(url)
    handle: StorageHandle = open_storage(url)
    repository = SourceRepository(handle)
    mirror = MirrorManager(sources_root, repository)
    compiler_repository = CompilerRepository(handle)
    compiler = BookCompiler(
        sources_root,
        repository,
        compiler_repository,
        verifier=mirror.verify_snapshot,
    )
    definition = default_ai_agent_book_definition(
        pinned_branch="main",
        repository_url=str(fixture.root),
    )
    snapshot = mirror.sync(definition).snapshot
    compile_result = compiler.compile(snapshot, incremental=False, full_rebuild=False)
    experiment_repository = ExperimentRepository(handle)
    evidence = ExperimentEvidence(handle)
    service = ExperimentService(
        repository=experiment_repository,
        compiler_repository=compiler_repository,
        source_repository=repository,
        evidence=evidence,
        experiments_root=experiments_root,
        sources_root=sources_root,
    )
    return {
        "fixture": fixture,
        "mirror": mirror,
        "compiler": compiler,
        "compiler_repository": compiler_repository,
        "experiment_repository": experiment_repository,
        "service": service,
        "repository": repository,
        "handle": handle,
        "snapshot": snapshot,
        "compile_run": compile_result.run.run_id,
        "definition": definition,
        "sources_root": sources_root,
        "experiments_root": experiments_root,
    }


def threshold_gate(
    gate_id: str,
    metric_id: str,
    expected: float,
    *,
    operator: str = ">=",
    blocking: bool = True,
) -> GateDefinition:
    return GateDefinition(
        gate_id=gate_id,
        description=f"{metric_id} {operator} {expected}",
        gate_type=GateType.THRESHOLD,
        metric_id=metric_id,
        expected=expected,
        operator=operator,
        blocking=blocking,
    )


def register_first_candidate(
    harness: dict,
    *,
    run_steps: list[list[str]] | None = None,
    fixtures: list[str] | None = None,
    gates: list[GateDefinition] | None = None,
    experiment_type: str = "DETERMINISTIC_UNIT",
    dependency_ok: bool = True,
) -> dict:
    """Discover, register and prepare the first candidate (实验 4-1)."""
    discover = harness["service"].discover(harness["compile_run"])
    assert discover["created"] >= 1
    candidates = harness["service"].candidates(compile_run_id=harness["compile_run"])
    candidate = candidates[0]
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="acceptance test",
        experiment_type=experiment_type,
        run_steps=run_steps,
        gates=gates,
        fixtures=fixtures,
    )
    harness["service"].prepare(
        registered["experiment_id"],
        dependency_ok=dependency_ok,
        credential_ok=True,
        hardware_ok=True,
    )
    return registered
