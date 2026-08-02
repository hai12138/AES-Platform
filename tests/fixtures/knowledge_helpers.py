"""Shared knowledge-domain test helpers (fixtures, fake providers, harness)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aes_book.compiler import BookCompiler
from aes_book.fixtures.git_repo import GitFixtureBuilder, APACHE_LICENSE_TEXT
from aes_book.mirror import MirrorManager
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage.compiler_repository import CompilerRepository
from aes_book.storage.repository import SourceRepository
from aes_core.errors import ProviderUnavailableError
from aes_core.errors import ErrorCode
from aes_core.providers import ExtractionModelProvider, ProviderContext
from aes_knowledge.atomizer import KnowledgeAtomizer
from aes_knowledge.extractors.model import ModelAssistedExtractor
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


class FakeExtractionProvider(ExtractionModelProvider):
    """Deterministic fixture provider; never touches a real model."""

    def __init__(
        self,
        *,
        output: list[dict[str, Any]] | None = None,
        mode: str = "valid",
        fail_count: int = 0,
    ) -> None:
        self.output = output or [
            {
                "type": "Principle",
                "title": "模型提取原则",
                "statement": "模型辅助提取应记录 Provider 与 Prompt 版本。",
                "model_confidence": 0.99,
                "model_name": "fake",
                "model_version": "1.0",
            }
        ]
        self.mode = mode
        self.fail_count = fail_count
        self.calls = 0

    @property
    def name(self) -> str:
        return "fake-provider"

    def initialize(self, context: ProviderContext) -> None:
        return None

    def close(self) -> None:
        return None

    def extract(self, blocks: list[dict[str, Any]], *, knowledge_type: str) -> list[dict[str, Any]]:
        self.calls += 1
        if self.mode == "unavailable":
            raise ProviderUnavailableError(
                ErrorCode.PROVIDER_UNAVAILABLE, "fake provider unavailable"
            )
        if self.mode == "timeout":
            raise TimeoutError("fake provider timeout")
        if self.mode == "malformed":
            return [{"type": "NotAType", "title": 1}]  # invalid schema
        if self.fail_count and self.calls <= self.fail_count:
            raise RuntimeError("transient provider failure")
        return list(self.output)


def build_knowledge_harness(
    tmp_path: Path,
    *,
    provider: FakeExtractionProvider | None = None,
    corpus: dict[str, str] | None = None,
    home: Path | None = None,
) -> dict:
    """Full stack: fixture repo -> mirror -> compile -> repositories."""
    fixture = GitFixtureBuilder(tmp_path / "fixture")
    fixture.write("LICENSE", APACHE_LICENSE_TEXT)
    for rel_path, content in (corpus or DEFAULT_CORPUS).items():
        fixture.write(rel_path, content)
    fixture.commit("knowledge corpus")
    db_dir = home / "db" if home else tmp_path
    sources_root = home / "sources" if home else tmp_path / "sources"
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
    knowledge_repository = KnowledgeRepository(handle)
    model_extractor = None
    if provider is not None:
        model_extractor = ModelAssistedExtractor(provider)
    atomizer = KnowledgeAtomizer(
        compiler_repository,
        knowledge_repository,
        repository,
        model_extractor=model_extractor,
    )
    return {
        "fixture": fixture,
        "mirror": mirror,
        "compiler": compiler,
        "compiler_repository": compiler_repository,
        "knowledge_repository": knowledge_repository,
        "atomizer": atomizer,
        "repository": repository,
        "handle": handle,
        "snapshot": snapshot,
        "definition": definition,
    }


DEFAULT_CORPUS = {
    "book/chapter1.md": (
        "# 第 1 章\n\n"
        "## 1.1 上下文窗口\n\n"
        "**上下文窗口**是指 Agent 单次决策可用的信息总量，是稀缺资源。\n\n"
        "Agent 开发应当遵循最小上下文原则。\n"
    ),
    "book/chapter2.md": (
        "# 第 2 章\n\n"
        "## 2.1 模式\n\n"
        "### 记忆模式 Pattern\n\n优点：降低重复调用。限制：占用窗口。\n\n"
        "### 反模式 Anti-Pattern\n\n缺点：无限拼接历史导致退化。\n"
    ),
    "book/chapter3.md": (
        "# 第 3 章\n\n"
        "## 3.1 约束\n\n"
        "不得无限拼接历史；必须限制上下文窗口大小。\n\n"
        "## 3.2 指标\n\n指标：任务成功率（公式：成功数/总数）。\n"
    ),
    "book/chapter4.md": (
        "# 第 4 章\n\n"
        "## 4.1 实验\n\n"
        "### 实验 4-1\n\n实验目的：验证上下文压缩的有效性。验收门禁：任务成功率不低于 90%。\n"
    ),
    "book/chapter5.md": (
        "# 第 5 章\n\n"
        "## 5.1 步骤\n\n1. 读取上下文\n2. 过滤噪声\n3. 构造提示词\n\n"
        "## 5.2 清单\n\n- [ ] 检查工具描述\n- [ ] 检查权限\n"
    ),
    "docs/EXPERIMENT_STATUS.md": "| 实验 | 状态 |\n| --- | --- |\n| 4-1 | 通过 |\n",
}
