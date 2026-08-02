# AES Lab 开发环境说明

## 1. 本机 uv 缓存目录权限限制（环境事实，非产品缺陷）

本机默认 uv 缓存目录 `C:\Users\董志海\AppData\Local\uv\cache` 存在权限限制
（初始化时报 `os error 183`），导致裸执行 `uv sync` / `uv run` 失败。

开发与验收命令统一使用可配置缓存目录变通执行：

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'
uv sync
uv run pytest tests/contract
```

该问题与 AES Lab 产品无关：uv 缓存目录本身支持通过环境变量配置。

## 2. 可配置缓存目录（产品侧约定）

* 产品配置提供可选的 `cache.dir` 键（`ConfigSchema.cache_dir`），默认由平台解析，**不得硬编码任何本机临时路径**；
* 任何阶段不得把 `$env:TEMP`、具体用户名或机器路径写入产品代码；
* 日志与报告不得记录用户级绝对路径作为配置依据。

## 3. 常用命令

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'
uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/acceptance
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

## 4. 平台说明

* 开发主力平台：Windows（本机）；
* Linux/macOS 由 cross-platform 测试与后续阶段验收覆盖；
* 路径语义、环境变量解析、文件事务在不同平台的行为差异均有测试覆盖。

## 5. S2：来源镜像与测试环境

* S2 全部必选测试使用本地 Git Fixture（临时目录构建），不依赖网络；
* 可选真实网络测试 `tests/network/test_ai_agent_book_network.py` 默认不执行，
  显式启用需设置环境变量并加 `-m network`：

  ```powershell
  $env:AES_AI_AGENT_BOOK_URL = "https://github.com/bojieli/ai-agent-book"
  $env:AES_AI_AGENT_BOOK_COMMIT = "<完整 40 位 commit SHA>"
  uv run pytest tests/network -m network
  ```

* 网络失败按环境错误处理（skip），不解释为产品逻辑失败；
* Windows 符号链接用例在无开发者模式/管理员权限时跳过（含前置检查测试）；
  在具备权限的 Windows 或 Linux CI 中补跑：

  ```powershell
  uv run pytest tests/security -k symlink -v
  ```

* 独立只读审查隔离机制见 `docs/development/review-isolation.md`。

## 6. S3：Book Compiler 与 CLI

* S3 引入依赖 `markdown-it-py`（CommonMark/GFM 兼容 AST 解析器）与 `mdit-py-plugins`
  （front_matter / footnote / tasklists / texmath），首次 `uv sync` 需一次网络解析；
* Parser 版本常量：`aes_book.compiler.parser.PARSER_VERSION`；
  Compiler 版本常量：`aes_book.compiler.COMPILER_VERSION`；
* CLI 命令（冻结命令不更名，扩展命令为新增）：

  ```powershell
  uv run aes book compile <snapshot> [--incremental | --full-rebuild] [--json]
  uv run aes book inspect <snapshot> [--json]
  uv run aes book inspect-block <block-id> [--json]
  uv run aes book validate <snapshot> [--json]
  uv run aes book diff <old> <new> [--json]
  uv run aes book status <snapshot> [--json]
  ```

* CLI 默认使用 `AES_HOME`（或 `~/.aes`）下的 `db/aes.sqlite3` 与 `sources/`；
  测试通过设置 `$env:AES_HOME` 指向临时目录隔离；
* 编译只读取 S2 不可变快照，不访问网络、不执行仓库代码。

## 7. S4：Knowledge Atomizer 与 Evidence Graph

* S4 引入 `aes-knowledge` 包（依赖 aes-core/aes-storage/aes-book），无新增外部依赖；
* 模型辅助提取使用 S1 `ExtractionModelProvider` 接口；测试使用 Fake/Deterministic Provider，
  不依赖真实云端模型与网络；
* 版本常量：`aes_knowledge.EXTRACTOR_VERSION` / `CONTEXT_VERSION` / `PROMPT_VERSION`；
* CLI（冻结命令不更名）：

  ```powershell
  uv run aes knowledge build <compile-run> [--incremental | --full-rebuild] [--json]
  uv run aes knowledge status <compile-run> [--json]
  uv run aes knowledge inspect <knowledge-id> [--json]
  uv run aes knowledge list [--status ...] [--json]
  uv run aes knowledge review [--json]
  uv run aes knowledge accept <knowledge-id> --reason <r> [--dry-run] [--json]
  uv run aes knowledge reject <knowledge-id> --reason <r> [--dry-run] [--json]
  uv run aes knowledge trace <knowledge-id> [--json]
  uv run aes evidence node/neighbors/path/validate [--json]
  ```

* 审核状态变更命令必须提供 `--reason`，支持 `--dry-run`，不静默批量接受模型结果；
* 知识原子 ID 格式：`KA-<snapshot-slug>-<content-hash-12>`（确定性，不依赖 DB 自增）。
