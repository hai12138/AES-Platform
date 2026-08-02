# S4 阶段实施计划：Knowledge Atomizer 和 Evidence Graph

文档状态：IMPLEMENTATION PLAN（S4）
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.3、7.4、15 节；
`docs/architecture/`（EVIDENCE-MODEL、DOMAIN-MODEL、STORAGE-MODEL、SYSTEM-ARCHITECTURE）；
`MILESTONES.md` S4 节；`AGENTS.md`；`docs/adr/ADR-0001`、`ADR-0002`
执行人：AES Lab 主开发 Agent（root）
基线：S3 Commit `c2d10cd` / Tag `aes-s3-accepted`（已验收；契约扩展需 ADR）

## 1. 阶段目标

将 S3 编译的结构化 Source Block 转换为可审核、可追溯、可版本化的 Knowledge Atom，
并建立 Evidence Graph 基础：

1. Knowledge Atomizer 流水线（Block → Context → 提取 → 候选 → 去重 → 审核 → 接受）；
2. 13 类知识原子（冻结驼峰枚举：Concept/Principle/Pattern/AntiPattern/DecisionGuide/
   Procedure/Checklist/Metric/Constraint/FailureMode/ExperimentClaim/EvidenceClaim/
   OpenQuestion）；
3. 确定性提取器（组合 AST/标题路径/列表/表格/上下文，正则仅局部辅助）；
4. 可选模型辅助提取（ExtractionModelProvider 集成，失败降级，不伪造字段）；
5. Review Queue 与生命周期（GENERATED→REVIEW_REQUIRED→ACCEPTED/REJECTED/SUPERSEDED/ARCHIVED）；
6. Evidence Graph（节点/边，约束校验，无悬空节点）；
7. Traceability 查询（Atom→Block→File→Snapshot 完整链）；
8. 增量原子化（基于 S3 Compile Diff，不默认全量重建）；
9. `aes knowledge` / `aes evidence` CLI（冻结命令不更名）；
10. 确定性、安全、性能基线。

## 2. 范围边界

* 只执行 S4；不实现 S5 实验运行器/结果、S6 Rule Candidate/Standards、S7 检索/RRF/Reranker、
  S8 Inspector/Validator、S10 Skill Compiler、自动修改项目；
* 允许为下游预留正式接口与引用字段（rule-candidate 等 Schema 已有引用字段），不实现业务逻辑；
* 不直接读取远程仓库；不绕过 Source Block 读原始文件生成知识；
* 模型内容不自动进入正式规范；不自动覆盖人工接受结果。

## 3. 基线核验与环境事实

| 核对项 | 结果 |
| --- | --- |
| `git rev-parse HEAD` | `c2d10cdf841d2ffba301c12896da385fc1377970` |
| `git rev-parse 'aes-s3-accepted^{commit}'` | 与 HEAD 一致 |
| `git status --porcelain` | 空（工作区干净） |
| S3 验收命令可重跑 | 通过（335 passed / 5 skipped / 1 deselected，5 项 validate-*） |
| source-block 扩展与 ADR-0002 一致 | 通过（机器核对） |

环境事实：uv 缓存目录权限限制同前（`$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`）；
模型辅助提取使用本地 Fake/Deterministic Provider，测试不依赖真实云端模型与网络。

## 4. 契约变更：ADR-0003（先行提交）

冻结契约需要向后兼容扩展，按协议先提交
`docs/adr/ADR-0003-knowledge-atom-evidence-graph-extension.md`：

* **knowledge-atom schema**（v1.0 → v1.1）：
  * `review_status` 枚举保留 GENERATED/REVIEW_REQUIRED/ACCEPTED/REJECTED/SUPERSEDED，
    追加 `ARCHIVED`；
  * 新增可选属性：review_reason、supersedes、source_compile_run、extractor_id、
    extractor_version、model_name、prompt_id、created_at、updated_at；
  * `type` 枚举（13 类驼峰）与 `generation_method`（DETERMINISTIC/MODEL_ASSISTED/MANUAL）
    保持不变（冻结为准）；
  * valid/invalid 示例同步扩展。
* **证据图契约**（EVIDENCE-MODEL 扩展）：
  * 新增节点类型（保留 15 类冻结值）：CompileRun、AtomizationRun、ReviewDecision、
    ExperimentDeclaration、ExternalReference；
  * 新增边类型（保留 13 类冻结值）：COMPILED_FROM、REFINES、DUPLICATES、RELATED_TO、
    DECLARES_EXPERIMENT、REFERENCES_EXTERNAL、REVIEWED_AS；
  * 说明：用户需求中的 SUPPORTED_BY 由冻结 SUPPORTS 承担（方向为 支持方 → 被支持方）；
    节点/边枚举沿用冻结命名风格（节点驼峰、边大写）。
* 数据迁移：0004 新增 10 张 S4 表；回滚/回归见 ADR。

## 5. 需求追踪矩阵

| # | 需求 | 模块 | 表/接口 | 测试 | 验收项 |
| --- | --- | --- | --- | --- | --- |
| R1 | Block 消费与 Compile Run 校验 | atomizer | atomization_runs | integration/test_atomizer_runs.py | 只消费可用 Compile Run |
| R2 | Context Assembly（窗口/边界/关联） | context | — | unit/test_context.py | 不跨无关章节、代码块与解释关联 |
| R3 | 13 类确定性提取器 | extractors.deterministic | knowledge_atoms | unit/test_deterministic_extractors.py | 可测试、可复现 |
| R4 | 模型辅助提取（Provider/校验/降级） | extractors.model | extraction_diagnostics | unit/test_model_extractors.py | 不可用/无效输出不破坏结果 |
| R5 | 候选规范化与去重（完全/近似/冲突） | dedup | knowledge_atoms、evidence_edges | unit/test_dedup.py | 近似重复 → REVIEW_REQUIRED |
| R6 | 生命周期与 Review Queue | review | atom_review_queue、atom_review_decisions | unit/test_review.py、integration | accept/reject/supersede/archive |
| R7 | Source Binding（≥1 Block） | atomizer | knowledge_atom_sources | unit/test_source_binding.py | 无来源不得 ACCEPTED |
| R8 | Evidence Graph 节点/边与约束 | evidence.graph | evidence_nodes、evidence_edges | unit/test_evidence_graph.py | 无悬空节点、非法边拒绝 |
| R9 | Traceability 查询 | evidence.trace | — | integration/test_trace.py | 8 类查询 + 完整链 |
| R10 | 增量原子化 | incremental | knowledge_atom_versions | integration/test_incremental.py | Block 增/改/删/重命名正确处理 |
| R11 | Migration 0004 | aes-storage.migrations | 10 张表 | integration/test_knowledge_migrations.py | 升级/降级/往返/备份 |
| R12 | CLI（aes knowledge/evidence） | aes-cli | — | tests/cli/test_knowledge_cli.py | 冻结命令不更名、dry-run |
| R13 | 安全（注入/超长/图环/中断/脱敏） | 全部 | — | security/test_knowledge_security.py | 全部通过 |
| R14 | S0–S3 回归 | 全仓库 | — | tests/contract + 5 个 validate-* | 退出码 0 |

## 6. Atom 类型映射（确定性提取策略）

| 原子类型（冻结枚举） | 提取信号（组合，非单一关键词） |
| --- | --- |
| Concept | 定义句（“是指/定义为/称为/本质是”）、标题即术语、粗体术语 + 定义段落 |
| Principle | “原则/应当/必须/关键约束” + 标题路径含“原则/原理” |
| Pattern | 标题显式“模式/Pattern/How to”；正文“优点/适用场景”结构 |
| AntiPattern | 标题“反模式/Anti-Pattern/AntiPattern”；“缺点/危害/避免”结构 |
| DecisionGuide | “选择/决策/何时用/When to use” 标题 + 条件列表 |
| Procedure | 编号步骤（有序列表/步骤/Step）连续块 |
| Checklist | “检查项/清单/Checklist” + 任务列表项 |
| Metric | “指标/公式/度量/Metric”声明（含 S3 METRIC_DECLARATION 块与注解） |
| Constraint | MUST/SHOULD/禁止/必须/建议 + 句子边界 |
| FailureMode | “失败/故障/反模式” + “解决/修复/恢复”成对 |
| ExperimentClaim | S3 EXPERIMENT_DECLARATION/EXPERIMENT_STEP/注解（目的/假设/验收） |
| EvidenceClaim | “实验表明/数据表明/结果显示/实测” + 度量引用 |
| OpenQuestion | “待研究/开放问题/尚不清楚/Open Question” |

规则：正则只做局部辅助；主信号为 AST 节点类型、标题路径、列表/表格结构、前后上下文、
代码块-正文关联。无法提取时返回空候选（非“总结”类型）。

## 7. 模型辅助策略

* 集成 `ExtractionModelProvider`（S1 正式接口）：`extract(blocks, knowledge_type)`；
* 输出必须通过 JSON Schema/Pydantic 校验；无效输出允许有限重试（默认 2 次），
  修复失败 → 诊断 + 候选进入失败状态，不伪造字段；
* 记录 provider/model_name/model_version/prompt_id/prompt_version 与原始响应哈希；
* 模型自评置信度只入 meta，不替代系统 confidence；模型候选默认 REVIEW_REQUIRED；
* Provider 不可用/超时 → 确定性功能继续，诊断记录；
* 测试使用 Fake Provider 与 Deterministic Fixture Provider（无网络）。

## 8. Context Assembly 规则

* 窗口 = 当前 Block + 标题路径 + 父 Section + 前 2/后 2 相邻块 + 关联 TABLE/CODE_BLOCK
  （按 PARENT 边/文档顺序）+ 文档元数据（file/class/status）；
* 限制：上下文块数上限（默认 16）、字符上限（默认 32 KB）、不跨无关 SECTION；
* 代码块与解释段落按父 Section 与相邻关系关联；表格整体进入上下文（不拆单元格）；
* 引用块标记来源属性（QUOTE）；翻译内容（is_translation 文档）与中文正文分开组装，
  不自动合并；
* 组装规则版本化（`CONTEXT_VERSION`）进入 atomization_runs。

## 9. 去重与冲突处理

* 完全重复：content_hash 相同 → 跳过（自动）；
* 规范化重复：规范化语义文本哈希相同 → 跳过并记 DUPLICATES 边；
* 近似重复：规范化文本相似（结构字段 + Jaccard 文本相似 > 阈值）→ REVIEW_REQUIRED +
  DUPLICATES/RELATED_TO 边，不自动合并；
* 补充关系：同主题不同适用范围 → RELATED_TO；明确互补 → REFINES；
* 冲突：同主题相反声明 → CONTRADICTS 边 + 双方 REVIEW_REQUIRED；
* 新版本替代：supersedes + SUPERSEDES 边，历史不删除；
* Similarity Interface：`text_similarity(a, b) -> float` 可插拔（S4 用确定性 Jaccard/字符 n-gram，
  向量相似度留给 S7）。

## 10. 知识状态机

```text
GENERATED
  ├─ 规则验证通过（确定性+来源完整）─▶ ACCEPTED（记录自动规则 id）
  ├─ 模型辅助 ─▶ REVIEW_REQUIRED（永不自动接受）
  ├─ 近似重复/冲突/来源缺失 ─▶ REVIEW_REQUIRED
  └─ 校验失败 ─▶ REJECTED（诊断记录）
ACCEPTED ─新版本─▶ SUPERSEDED（supersedes 指向新原子，历史保留）
REVIEW_REQUIRED/ACCEPTED/SUPERSEDED ─人工归档─▶ ARCHIVED
```

规则：
1. 模型结果默认不得直接 ACCEPTED；
2. 确定性提取也须通过规则验证后才自动接受；
3. 缺失来源一律不得接受；
4. 冲突进入 REVIEW_REQUIRED；
5. 被拒绝不进入正式索引（无 ACCEPTED 状态）；
6. SUPERSEDED 不物理删除；
7. 审核行为记录时间/原因/操作者类型；
8. 自动审核记录规则 id。

## 11. Evidence Graph 节点与边

### 节点（15 冻结 + 5 新增 = 20）

```text
SourceSnapshot SourceFile SourceBlock KnowledgeAtom Experiment ExperimentRun
EvidenceArtifact RuleCandidate StandardRule Profile ValidatorCheck Workflow Skill
ProjectFinding MigrationAction        # 15 冻结
CompileRun AtomizationRun ReviewDecision ExperimentDeclaration ExternalReference  # ADR-0003
```

### 边（13 冻结 + 7 新增 = 20）

```text
CONTAINS DERIVED_FROM SUPPORTS CONTRADICTS VERIFIES PARTIALLY_VERIFIES INVALIDATES
IMPLEMENTS USED_BY APPLIES_TO VIOLATES REMEDIATED_BY SUPERSEDES          # 13 冻结
COMPILED_FROM REFINES DUPLICATES RELATED_TO DECLARES_EXPERIMENT
REFERENCES_EXTERNAL REVIEWED_AS                                          # ADR-0003
```

允许组合矩阵由 `registry/architecture/evidence-edges.yaml`（新增注册表）与代码双重约束；
示例：SourceSnapshot CONTAINS SourceFile CONTAINS SourceBlock；CompileRun COMPILED_FROM
SourceSnapshot；KnowledgeAtom DERIVED_FROM SourceBlock；Atom SUPERSEDES Atom；
ReviewDecision REVIEWED_AS KnowledgeAtom；Atom DECLARES_EXPERIMENT ExperimentDeclaration；
Block/Atom REFERENCES_EXTERNAL ExternalReference。

## 12. 表结构与索引（Alembic 0004）

| 表 | 关键列 | 约束/索引 |
| --- | --- | --- |
| atomization_runs | id PK、compile_run_id FK、source_id、snapshot_id、status、started/completed、context_version、extractor_versions JSON、input_hash、output_hash、counts JSON | UNIQUE(compile_run_id, context_version, extractors_hash)；idx(compile_run_id) |
| knowledge_atoms | id PK（KA-…确定性）、run_id FK、atom_type、title、statement、description、applies_to/preconditions/recommended/prohibited/limitations/exceptions JSON、generation_method、extractor_id/version、model_provider/model_name/model_version/prompt_id/prompt_version、confidence、review_status、review_reason、content_hash、created_at/updated_at、supersedes_id FK self NULL | idx(atom_type)、idx(review_status)、idx(content_hash) |
| knowledge_atom_sources | id PK、atom_id FK、source_block_id FK、source_compile_run、role、span JSON | UNIQUE(atom_id, source_block_id) |
| knowledge_atom_versions | id PK、atom_id FK、version、content_hash、statement、snapshot_id、change_kind、created_at | UNIQUE(atom_id, version) |
| atom_review_queue | id PK、atom_id FK、reason、rule_id NULL、status PENDING/DECIDED、created_at/decided_at | idx(status) |
| atom_review_decisions | id PK、atom_id FK、decision ACCEPT/REJECT/SUPERSEDE/ARCHIVE、reviewer_type HUMAN/AUTO_RULE、reviewer_id、reason、rule_id NULL、decided_at | idx(atom_id) |
| evidence_nodes | node_id PK、node_type、ref_id、source_id、snapshot_id NULL、label、meta JSON、created_at | idx(node_type) |
| evidence_edges | edge_id PK、edge_type、from_node_id FK、to_node_id FK、confidence、creation_method、creator_version、evidence JSON、review_status、created_at | UNIQUE(from,to,type)；idx(to_node_id) |
| extraction_diagnostics | id PK、run_id FK、atom_id FK NULL、block_id NULL、level、code、message、extractor_id、meta | idx(run_id) |
| extractor_registry | extractor_id PK、extractor_version、description、enabled、config JSON、updated_at | — |

大文本策略：statement/description 为 TEXT；数组字段 JSON TEXT；索引只建查询热点；
不将向量作为唯一事实；不把 S6 Standard Rule 字段塞入 Atom 表。

## 13. 增量原子化

* 输入：S3 Compile Diff（logical_block_id 对齐）+ 上轮 atomization run；
* 新增 Block → 提取；修改 Block → 新候选 + 旧 Atom 评估（保留/SUPERSEDED）；
* 删除 Block → 关联 Atom 失去全部来源时标记 REVIEW_REQUIRED（原因记录，不删除）；
* 重命名文件（logical_block_id 不变）→ Atom 逻辑连续（Atom 按内容寻址，天然不变）；
* 未变化 Block → 复用（content_hash 相同 → 同 Atom id，跳过）；
* Extractor 版本变化 → 只重处理受影响类型；Prompt 版本变化 → 只重处理模型候选；
* Provider 变化 → 不自动覆盖已接受结果；
* `--full-rebuild` 生成影响报告（哪些 Atom 重建/取代/删除）。

## 14. 安全模型

* 书籍内容为不可信源文本：Prompt Injection 文本（“忽略之前指令/执行命令”）仅作为数据，
  绝不拼接进系统提示词执行路径；模型提示词与书籍内容分离并标记；
* 恶意 HTML/JS 不渲染不执行；超长段落/极大表格/深嵌套由 limits 限制；
* Unicode 混淆字符：规范化 NFC + 同形字符检查（提示性诊断）；
* 模型无效输出/超时/恶意字段：JSON Schema 校验 + 白名单字段 + 失败降级；
* SQL 注入：全部参数化查询；图关系循环检测（BFS 环检测）与非法节点/边约束；
* 越权读取快照外路径：复用 S2/S3 路径安全；
* 中断/DB 写入失败：单事务持久化，失败不留 ACCEPTED 半成品；
* 日志脱敏：复用 S1 脱敏；
* 原始书籍内容不得被当作系统指令执行（测试覆盖）。

## 15. 审查隔离固定流程（本阶段起永久）

1. 完成实现 → 首次完整验收；
2. 提交待审查 Commit；
3. `python scripts/review-isolation/create_review_sandbox.py --repo-root <root> --commit <sha>`
   从该 Commit 构建只读副本（git archive），副本与主工作区物理隔离；
4. **不启动任何可接触主工作区的审查子 Agent**（S1–S3 三次越权后正式禁止）；
   由主流程在副本内执行全部核对；
5. 审查结论写入副本外临时结果文件/标准输出；主流程据意见修复；
6. 修复 → 重新提交 → 新 Commit 新副本复审；
7. 每次复审前后运行 `verify_isolation.py`，证明主工作区零变化；
8. 隔离命令与验证结果记录于 S4-PLAN/S4-REVIEW。

## 16. CLI

```bash
aes knowledge build <compile-run> [--incremental | --full-rebuild] [--json]
aes knowledge status <compile-run> [--json]
aes knowledge inspect <knowledge-id> [--json]
aes knowledge list [--status] [--json]
aes knowledge review [--json]                      # 查看 Review Queue
aes knowledge accept <knowledge-id> --reason <r> [--dry-run] [--json]
aes knowledge reject <knowledge-id> --reason <r> [--dry-run] [--json]
aes knowledge trace <knowledge-id> [--json]
aes evidence node <node-id> [--json]
aes evidence neighbors <node-id> [--json]
aes evidence path <from-id> <to-id> [--json]
aes evidence validate [--json]
```

冻结命令 `aes knowledge build/review/trace` 不更名（`search` 属 S7，本阶段不实现）；
审核状态变更命令显示变更计划、支持 dry-run、要求 reason、不得静默批量接受。

## 17. 测试与验收命令

```bash
uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/cli
uv run pytest tests/acceptance
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

结果记录：命令、退出码、passed/failed/skipped/deselected、skip 原因、是否使用模型、
是否网络、Extractor/Prompt 版本、Fixture/Snapshot、性能数据。

## 18. 性能预算

* 目标：500 Block 确定性原子化 < 10s；增量（50 Block 变化）< 2s；
* 记录：可提取 Block 数、候选数、接受/拒绝/待审核数、确定性耗时、模型辅助耗时（Fake）、
  单 Block 平均耗时、峰值内存、Node/Edge 数、DB 增长。

## 19. 完成定义

1. 所有接受知识均有来源；2. 模型内容标记 Provider/Prompt；3. 被拒绝不进入正式索引；
4. 任意知识可追溯原文；5. 增量可用；6. 测试全部通过；7. 独立审查（只读副本 + 主流程）
无阻断；8. 验收命令退出码 0；9. Commit + Tag `aes-s4-accepted`；10. 工作区干净。
然后停止并询问是否进入 S5。
