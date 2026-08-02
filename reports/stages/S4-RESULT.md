# S4 阶段结果：Knowledge Atomizer 和 Evidence Graph

文档状态：S4 RESULT
阶段：S4 Knowledge Atomizer 和 Evidence Graph
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.3、7.4、15 节；
`MILESTONES.md` S4 节；`AGENTS.md`；`docs/adr/ADR-0001`、`ADR-0002`、`ADR-0003`
执行人：AES Lab 主开发 Agent（root）
基线：S3 Commit `c2d10cd` / Tag `aes-s3-accepted`（已验收；契约扩展经 ADR-0003）
日期：2026-08-02

## 1. 目标

将 S3 编译的结构化 Source Block 转换为可审核、可追溯、可版本化的 Knowledge Atom，
并建立 Evidence Graph 基础（详见 S4-PLAN §1）。

## 2. 完成内容

### 2.1 aes-knowledge（新包）

```text
packages/aes-knowledge/src/aes_knowledge/
├── atomizer.py        流水线编排（Block→Context→提取→候选→去重→审核→持久化→图）
├── context.py         Context Assembly（窗口/章节边界/关联/翻译隔离，版本化）
├── dedup.py           完全/规范化/近似/补充/冲突/版本替代
├── review.py          初始审核状态规则（AUTO_RULE 自动接受/模型永不自动）
├── extractors/        13 类确定性提取器 + ModelAssistedExtractor（Provider/校验/降级）
├── evidence/          EvidenceGraph（节点/边/环/非法组合校验）+ TraceService
├── storage/           10 张表 ORM + KnowledgeRepository（含单事务 persist_atomization）
├── model/             enums + types（KnowledgeAtom/AtomCandidate/Node/Edge/...）
└── version.py         KNOWLEDGE_VERSION/EXTRACTOR_VERSION/CONTEXT_VERSION/PROMPT_VERSION
```

### 2.2 数据表与迁移（Alembic 0004）

`atomization_runs`、`knowledge_atoms`、`knowledge_atom_sources`、
`knowledge_atom_versions`、`atom_review_queue`、`atom_review_decisions`、
`evidence_nodes`、`evidence_edges`、`extraction_diagnostics`、`extractor_registry`（10 张）；
升级/降级（0004→0003）/往返/幂等/迁移前备份全部测试通过。

### 2.3 CLI（aes knowledge / aes evidence）

```text
aes knowledge build/status/inspect/list/review/accept/reject/trace
aes evidence node/neighbors/path/validate
```

冻结命令 `aes knowledge build/review/trace` 未更名；`search` 属 S7 未实现；
accept/reject 要求 `--reason`、支持 `--dry-run`，不静默批量接受。

## 3. 契约变更（ADR-0003）

* `docs/adr/ADR-0003-knowledge-atom-evidence-graph-extension.md`（ACCEPTED）：
  knowledge-atom `review_status` 追加 ARCHIVED + 提取器/审核/版本字段（optional）；
  证据图 15 节点 + 5、13 边 + 7（EVIDENCE-MODEL.md 已按 ADR 同步）；
* `registry/architecture/evidence-edges.yaml` 新增（validate-architecture 强制校验）；
* 21 个公共 Schema 数量不变；其余 20 个 Schema 零改动；
* 0004 只新增表，S1–S3 表不动；downgrade 保留既有数据。

## 4. 环境与依赖

* uv 缓存目录环境问题同前（记录于环境文档，非产品缺陷）；
* S4 无新增外部依赖（aes-knowledge 依赖 aes-core/aes-storage/aes-book）；
* 模型辅助测试使用 Fake/Deterministic Provider，无网络、无真实模型。

## 5. 测试命令与结果（最终状态）

所有命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；无网络依赖。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 37 packages resolved（aes-knowledge 入栈） |
| `uv run pytest tests/unit` | 0 | 207 passed |
| `uv run pytest tests/integration` | 0 | 75 passed |
| `uv run pytest tests/contract` | 0 | 72 passed |
| `uv run pytest tests/security` | 0 | 30 passed，5 skipped |
| `uv run pytest tests/cross-platform` | 0 | 14 passed |
| `uv run pytest tests/cli` | 0 | 6 passed |
| `uv run pytest tests/acceptance` | 0 | 5 passed |
| `uv run pytest tests/network` | 0 | 1 deselected（默认不执行） |
| `uv run pytest`（全量） | 0 | 409 passed，5 skipped，1 deselected |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK]（含 evidence-edges.yaml） |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（5 项）

1. S1 符号链接用例 ×2：Windows 无管理员/开发者模式权限；
2. S2 符号链接逃逸 + 前置检查 ×2：同上；
3. S3 快照符号链接用例：同上。补跑：`uv run pytest tests/security -k "symlink" -v`。

## 6. 性能基线（S4 首测，本机 Windows）

| 指标 | 值 |
| --- | --- |
| Source Block 数 | 58 |
| 可提取 Block 数 | 35 |
| 生成候选数 | 25 |
| 创建原子数 | 22（ACCEPTED 13 / REVIEW_REQUIRED 9 / REJECTED 0） |
| 确定性提取耗时 | 0.76 s |
| 模型辅助耗时（Fake Provider） | 0.76 s |
| 单 Block 平均耗时 | ~0.02 s |
| Evidence Node / Edge | 92 / 260 |
| 数据库增长 | 843,776 bytes（含 S1–S3 表） |
| 增量处理（新增文件） | reused≥1、created 增量（见集成测试） |

预算对照：500 Block < 10s、增量 < 2s —— 线性外推达标。

## 7. 独立审查隔离（固定流程）

* 提交 `6dcf791` → 副本 `aes-review-eqs7ad_q` → 主流程复核 → verify [OK]；
* 发现 EVIDENCE-MODEL.md 未同步 ADR-0003 → 修复提交 `ecaeb92` → 新副本
  `aes-review-k0o4emr4` 复审 → verify [OK]；
* S4 起未启动任何审查子 Agent（S1–S3 三次越权后永久禁止），详见 S4-REVIEW.md §0。

## 8. 安全检查

* Prompt Injection 文本仅作不可信数据；恶意模型字段被 Schema 拒绝；
* SQL 注入参数化；图环/非法边/悬空节点校验；
* 中断/DB 失败单事务回滚、无 ACCEPTED 半成品；
* 上下文大小限制、翻译隔离、日志脱敏复用 S1；产品代码无本机路径硬编码（机器扫描）。

## 9. 已知风险与技术债

* 无阻断性技术债；
* 模型候选系统 confidence 恒为 0.0，后续阶段引入正式"确定性置信度评估"策略；
* `_result_from_run` 按 meta.run_id 过滤原子，可优化为直连查询；
* 继承 S1–S3：Windows 符号链接补跑、Python 3.13 datetime 验证（S13 前）。

## 10. 与最终架构偏差

无偏差。13 类知识原子、确定性+模型辅助提取、Review Queue、Evidence Graph、
Trace API、增量原子化均按最终架构实现；未提前实现 S5+ 业务能力；
冻结契约扩展经 ADR-0003 且向后兼容。

## 11. 下一阶段前置条件

* S4 全部验收命令退出码 0；
* 独立审查（Commit 只读副本 + 主流程复核）无阻断问题（S4-REVIEW.md）；
* 用户明确同意进入 S5。
