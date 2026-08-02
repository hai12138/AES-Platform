# S3 阶段结果：Book Compiler

文档状态：S3 RESULT
阶段：S3 Book Compiler
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.2、15 节；
`MILESTONES.md` S3 节；`AGENTS.md`；`docs/adr/ADR-0001`、`ADR-0002`
执行人：AES Lab 主开发 Agent（root）
基线：S2 Commit `fe87a93` / Tag `aes-s2-accepted`（已验收；契约扩展经 ADR-0002）
日期：2026-08-02

## 1. 目标

将 S2 不可变 `ai-agent-book` 快照确定性编译为可追溯、可增量更新的结构化 Source Block：

1. Markdown AST 编译流水线（markdown-it-py，非正则粗切分）；
2. Source File 分类（13 类，可追溯）；
3. 21 类 Source Block（冻结 14 + ADR-0002 扩展）；
4. 双 ID（snapshot_block_id + logical_block_id）；
5. Source Location 结构化映射；
6. 标题层级、代码块、表格、资源/链接、外部仓库、实验结构识别；
7. 编译状态机、原子持久化、失败回滚、幂等；
8. 基于 S2 Diff 的增量编译（`--full-rebuild` 可选）；
9. `aes book` CLI（冻结命令不更名）；
10. 确定性、可复现、安全限制、性能基线。

## 2. 完成内容

### 2.1 aes-book（compiler 子包）

```text
packages/aes-book/src/aes_book/compiler/
├── parser.py          markdown-it-py + mdit-py-plugins（front_matter/footnote/tasklists/texmath）
├── normalize.py       BOM/CRLF/NFC 固定策略
├── ids.py             snapshot_block_id（冻结 AAB 格式）+ logical_block_id（ADR-0002）
├── locations.py       行/列定位与 source_location 字符串
├── blocks.py          AST→Source Block（层级/代码/表格/列表/引用/内联链接与图片块）
├── classification.py  13 类文件分类（路径+内容依据，可追溯）
├── experiments.py     实验结构注解（标题/编号/目的/步骤/环境/指标/门禁）
├── resources.py       图片/链接/外部仓库引用解析（防穿越、不下载）
├── compiler.py        BookCompiler 编排（状态机/幂等/哈希/增量/映射/回滚）
├── errors.py / model.py
└── storage/           compiler_models + compiler_repository（8 张表事务持久化）
```

### 2.2 数据表与迁移（Alembic 0003）

`compile_runs`、`source_documents`、`source_blocks`、`source_block_edges`、
`source_block_annotations`、`source_resources`、`compile_diagnostics`、
`block_identity_mappings`（8 张）；升级/降级（0003→0002）/往返/幂等/迁移前备份全部测试通过。

### 2.3 CLI（aes-cli 包）

```text
aes book compile <snapshot> [--incremental | --full-rebuild] [--json]
aes book inspect <snapshot> [--json]
aes book inspect-block <block-id> [--json]
aes book validate <snapshot> [--json]
aes book diff <old> <new> [--json]
aes book status <snapshot> [--json]
```

冻结命令 `aes book compile/inspect` 未更名；Terminal 与 JSON 输出均支持。

## 3. 契约变更（ADR-0002）

* `docs/adr/ADR-0002-source-block-contract-extension.md`（ACCEPTED）：双 ID 语义、
  block_type 枚举向后兼容扩展、结构化定位字段、valid 示例扩展；
* S0 冻结的 21 个公共 Schema 数量不变；除 source-block 外其余 20 个 Schema 零改动；
* `source_block_id` pattern 不变（40 位指 commit SHA）；`logical_block_id` 为新增可选属性；
* 迁移 0003 只新增表，S2 表不动；回滚（downgrade）保留 S2 数据。

## 4. 环境与依赖

* uv 缓存目录环境问题同 S1/S2（记录于环境文档，非产品缺陷）；
* 新增依赖 `markdown-it-py`（4.2.0）与 `mdit-py-plugins`（0.6.1）为纯 Python、无原生依赖；
* 全部必选测试使用本地 Git Fixture，不依赖网络。

## 5. 测试命令与结果（最终状态）

所有命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；无网络依赖。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 36 packages resolved（aes-cli、markdown-it-py 入栈） |
| `uv run pytest tests/unit` | 0 | 169 passed |
| `uv run pytest tests/integration` | 0 | 58 passed |
| `uv run pytest tests/contract` | 0 | 65 passed |
| `uv run pytest tests/security` | 0 | 24 passed，5 skipped |
| `uv run pytest tests/cross-platform` | 0 | 12 passed |
| `uv run pytest tests/cli` | 0 | 3 passed |
| `uv run pytest tests/acceptance` | 0 | 4 passed |
| `uv run pytest tests/network` | 0 | 1 deselected（默认不执行） |
| `uv run pytest`（全量） | 0 | 335 passed，5 skipped，1 deselected |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK] |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（5 项）

1. S1 符号链接用例 ×2：Windows 无管理员/开发者模式权限（WinError 1314）；
2. S2 符号链接逃逸 + 前置检查 ×2：同上；
3. S3 快照符号链接用例：同上。

补跑命令（Linux CI 或具备权限的 Windows）：

```powershell
uv run pytest tests/security -k "symlink" -v
```

## 6. 性能基线（S3 首测）

| 指标 | 值 |
| --- | --- |
| 文件数 | 101（100 章 + 状态文件） |
| 输入字节 | ~19 KB |
| Block 数量（全量） | 1804 |
| 全量编译时间 | 0.96 s |
| 增量编译时间（10 文件修改） | 0.63 s |
| 编译状态 | COMPILED |

预算对照：全量 < 30s、增量 < 5s —— 达标（不牺牲结构完整性与追溯性）。

## 7. 独立审查隔离（固定流程）

* 提交待审查 Commit `d8fdb87` → 从 Commit 构建只读副本（git archive）→ 审查 → `verify_isolation`；
* 审查子 Agent 再次越权写入 `reports/junit-s3.xml`：按协议恢复（删除生成物）、审查作废、
  改为主流程只读副本复核；最终 `verify_isolation.py` → [OK]；
* 机制升级：自 S3 起永久禁止子 Agent 审查（详见 S3-REVIEW.md §0 与 review-isolation.md）。

## 8. 安全检查

* 超大文件/超长行/无效 UTF-8/二进制伪装（NUL）拒绝；深嵌套 max_depth 限制；
* 符号链接快照文件拒绝；资源路径穿越 ESCAPE 诊断；远程资源不下载；
* HTML/JS/代码不渲染不执行；失败清理；DB 写入失败整体回滚、无半成品；
* 产品代码无本机路径/用户名硬编码（机器扫描）。

## 9. 跨平台检查

* CRLF/CR 归一化后与 LF 产生相同块哈希；UTF-8 BOM 剥离且不改变哈希；NFC 固定；
* ID 使用正斜杠路径，跨平台一致；位置计算与行尾无关。

## 10. 已知风险与技术债

* 无阻断性技术债；
* 内联链接/图片块 raw 为确定性重建形式（父块与 resources 保留精确原文），
  建议在 API 文档明示；
* markdown-it-py 单行块引用深度归一化（约 20 层），深度防护由 Builder 层执行；
* `aes-cli` 直接接线 aes-book（aes-api/aes-updater 依赖留待后续阶段）；
* 继承 S1/S2 风险：session 自动提交语义、Python 3.13 datetime（S13 前验证）。

## 11. 与最终架构偏差

无偏差。Markdown AST 编译、稳定 ID、Source Location、增量编译、状态机、安全限制
均按最终架构实现；未提前实现 S4+ 业务能力；冻结契约扩展经 ADR-0002 且向后兼容。

## 12. 下一阶段前置条件

* S3 全部验收命令退出码 0；
* 独立审查（Commit 只读副本 + 主流程复核）无阻断问题（S3-REVIEW.md）；
* 用户明确同意进入 S4。
