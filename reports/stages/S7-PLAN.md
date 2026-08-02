# S7 阶段计划：混合检索和检索评估

文档状态：S7 PLAN
阶段：S7 混合检索和检索评估
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5.2、5.3、7.2、10 节；
`MILESTONES.md` S7 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S6-RESULT/S6-REVIEW
基线：S6 Commit `43925e7` / Tag `aes-s6-accepted`（已验收；本阶段不修改已冻结契约）
日期：2026-08-02

## 1. 阶段目标

建立针对 Source Block、Knowledge Atom、Experiment、Standard Rule 和 Profile 的
权威感知混合检索系统，并通过可重复的检索评估数据集验证召回、排序、引用与权限过滤质量。

```text
Versioned Knowledge Assets
→ Index Eligibility → Document Projection → Full-text Index → Vector Index
→ Query Understanding → Exact Lookup → Sparse Retrieval → Dense Retrieval
→ Fusion → Optional Reranking → Authority and Status Filtering
→ Context Assembly → Citation Validation → Search Result → Retrieval Evaluation
```

S7 只返回检索结果与引用，不返回项目审查结论；不提前实现 S8 项目扫描/违规检测、
S9 Runtime Evaluation、S10 Skill 工作流、S11 MCP/工具 Adapter 或项目自动改造。

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `43925e7` | [OK] |
| `aes-s6-accepted` == `43925e7` | [OK] |
| 工作区干净 | [OK] |
| S0–S6 契约/迁移/阶段报告可读 | [OK] |
| S6 证据图扩展与 ADR-0005 一致 | [OK] |
| standard-rule / rule-candidate Schema v1.1 | [OK]（不修改） |
| 权威分层（Atom/Candidate/Rule/Result/Source Block）不混淆 | [OK] |

## 3. 需求—模块—数据表—测试—验收追踪矩阵

| 需求 | 模块（aes_knowledge.retrieval） | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- |
| Document Projection | projection | search_documents/_projections/_sources | unit+integration | 派生数据可重建 |
| FTS5 全文（含中文） | fts5 | search_documents + FTS5 虚拟表（sparse_index_metadata） | unit+integration | 中文/英文/规则号 |
| Vector Store（LanceDB 默认） | vector | dense_index_metadata（LanceDB 文件） | unit+integration | 可重建、模型变化分版本 |
| Embedding Provider | providers | — | unit+security | 降级可用 |
| Query Analyzer | query | — | unit | 类型识别/精确 ID |
| Sparse/Dense/Fusion(RRF) | retrieval | — | unit+integration | 精确匹配不降位 |
| Reranker Provider | providers | — | unit+security | 失败回退融合排序 |
| 权威/状态过滤 | filtering | search_index_members | integration+security | 泄漏=0 |
| Citation | citation | search_citations | integration+security | 引用校验 |
| Context Assembly | context | — | unit+integration | 知识单元边界截断 |
| Index Snapshot/激活/回滚 | index | search_index_snapshots/_members | integration+security | 不可变/回滚 |
| 增量索引/Full Rebuild | index | search_index_members | integration | 一致 |
| Retrieval Dataset | evaluation | retrieval_datasets/_cases/_relevance_labels | contract | 数据集版本 |
| 指标 Recall/MRR/nDCG… | evaluation | retrieval_eval_runs/_metrics/_diagnostics | unit+integration | 可复现 |
| 基线对比/报告 | evaluation | retrieval_eval_runs | integration | 五条基线 |
| CLI | aes-cli | — | cli | 冻结命令不更名 |
| Migration 0007 | aes-storage | 17 张检索表 | integration | 升级/降级/往返 |
| 性能基线 | 全部 | — | integration | 记录 P50/P95 |

## 4. 架构决策（不修改冻结契约）

1. **模块归属**：检索子系统实现为 `aes-knowledge` 包内 `aes_knowledge/retrieval/` 子包。
   冻结架构清单（registry/architecture/module-dependencies.yaml）无独立检索模块，
   冻结 CLI 命名空间为 `aes knowledge search`；新增独立模块或修改清单属于冻结契约变更，
   本阶段避免该变更。检索核心不 import aes-experiments/aes-standards，
   通过 `EntityProjector` 协议 + CLI 层组合注入外部域投影器，避免模块依赖环。
2. **LanceDB 定位**：可重建派生向量索引（STORAGE-MODEL §3），SQLite 保存向量元数据、
   版本与哈希；`VectorStore` 接口可插拔，LanceDB 为默认实现，不可用时自动降级
   本地确定性向量存储（`LocalVectorStore`，纯 Python 余弦），检索核心不依赖网络。
3. **中文全文策略**：FTS5 `unicode61` + 查询/索引前置 CJK 字符级切词（连续 CJK
   字符间插入空格）。理由：无外部分词依赖、跨平台确定性一致、术语与规则号可精确检索；
   记录为 `tokenizer_version = "cjk-char-v1"`。SQLite 3.45 同时支持 trigram，
   作为可选模式，默认采用字符级方案以保持行为一致。
4. **Embedding**：通过 S1 `EmbeddingProvider` 接口；默认推荐 `BAAI/bge-m3`
   但不在核心逻辑硬编码；模型名/维度/版本进入索引 Manifest；测试使用
   `DeterministicEmbeddingProvider`（基于规范化文本哈希的固定维度向量）。
5. **Reranker**：通过 S1 `RerankerProvider` 接口；无 Reranker 时混合检索完整可用；
   `DeterministicReranker` 供测试；失败回退融合排序并记录。
6. **权威层级 L0–L8**：正式枚举 `AuthorityLevel`，过滤在融合后、返回前确定性执行；
   权威权重不改变相关性排序位置，只做分层分组与状态过滤。
7. **ID 生成**：`search_document_id` = `doc:<TYPE>:<entity_id>:<version>`；
   index_snapshot_id 采用稳定哈希（`SNAP-<12hex>`），不使用时间戳或自增。
8. **无冻结契约修改**：本阶段新增检索/评估表（派生数据）与 CLI 命令；
   `evaluation-dataset.schema.yaml` / `evaluation-result.schema.yaml` 保持不动
   （S7 检索评估数据集使用自己的 case 结构，S9 运行时评估再使用冻结评估 Schema）。

## 5. 检索对象与权威层级

```text
L0 SOURCE_BLOCK            原始 Source Block
L1 KNOWLEDGE_ATOM          GENERATED / REVIEW_REQUIRED
L2 KNOWLEDGE_ATOM          ACCEPTED
L3 EXPERIMENT / EXPERIMENT_RESULT 未审核
L4 EXPERIMENT_RESULT       已审核
L5 RULE_CANDIDATE
L6 STANDARD_RULE           EXPERIMENTAL
L7 STANDARD_RULE           STABLE
L8 STANDARD_RELEASE / PROFILE 已发布
```

默认规范查询优先 L7/L8/L2；研究模式（--include-candidates）才含 L1/L3/L5；
REJECTED/ARCHIVED/REMOVED 默认不进入结果；已废弃规则返回时标记替代规则。

## 6. Document Projection（projection_version = "p1"）

```yaml
document_id: doc:<TYPE>:<entity_id>:<version>
document_type: SOURCE_BLOCK|KNOWLEDGE_ATOM|EXPERIMENT|EXPERIMENT_RESULT
               |RULE_CANDIDATE|STANDARD_RULE|PROFILE|STANDARD_RELEASE
entity_id / entity_version / title / body / summary / keywords
heading_path / category / status / authority_level / applies_to
source_snapshot / source_blocks / evidence_level / language
content_hash / projection_version / updated_at
```

正文只取语义字段（标题、摘要、正文、适用条件、限制、例外、指标名等），
不拼接敏感字段、审批理由、密钥与绝对路径。

## 7. 检索流程与过滤顺序

```text
Query Analyzer（EXACT_ID_LOOKUP 优先）
→ Exact Lookup（ID/规则号/版本精确匹配，分组置顶）
→ Sparse（FTS5 BM25，字段权重 title>heading_path>body）
→ Dense（EmbeddingProvider 可用时，cosine top-K）
→ RRF Fusion（k=60，记录各路排名与分数）
→ 可选 Reranker（数量/长度受限，失败回退）
→ 确定性过滤（type/status/authority/evidence/profile/snapshot/release/deprecated）
→ Citation 校验（来源 Block 存在、行号一致、内容哈希匹配）
→ Search Result（相关度与权威状态分开展示）
```

## 8. Index Snapshot 与增量

状态 BUILDING/READY/PARTIAL/FAILED/SUPERSEDED/ARCHIVED；READY 不可变；
新索引验证通过后才激活；可回滚旧快照；结果记录所用快照。
增量：内容哈希未变复用；状态变化更新过滤元数据；删除实体移出活跃索引但保留历史快照；
Embedding 模型变化建新 Dense Index；Projection 版本变化重建受影响对象；
失败不破坏当前 READY；支持显式 Full Rebuild 且与增量一致。

## 9. 数据表与 Migration 0007

`search_documents`、`search_document_sources`、`search_projections`、
`search_index_snapshots`、`search_index_members`、`sparse_index_metadata`、
`dense_index_metadata`、`retrieval_configs`、`search_runs`、`search_results`、
`search_citations`、`retrieval_datasets`、`retrieval_cases`、
`retrieval_relevance_labels`、`retrieval_eval_runs`、`retrieval_metrics`、
`retrieval_diagnostics`（17 张）。升级/降级/往返/备份/失败回滚测试；
FTS5 虚拟表与检索表同库，由稀疏索引元数据登记；向量文件存
`<aes_home>/indexes/lancedb/`，SQLite 只存元数据与哈希。

## 10. 评估数据集与指标

Case：query/query_type/language/filters/expected_exact_ids/relevant_documents/
relevance_grades/forbidden_documents/expected_authority/expected_citations/notes。
指标：Recall@K、Precision@K、MRR、nDCG@K、Hit Rate、Exact Lookup Accuracy、
Filter Accuracy、Authority Ranking Accuracy、Citation Accuracy、
Citation Completeness、No-answer Accuracy、Latency、Index Freshness。
五条基线：Exact-only / BM25-only / Dense-only / BM25+Dense RRF / +Reranker。

## 11. 质量门禁（Fixture 规模约 120+ 文档 / 40+ Case）

* Exact Lookup Accuracy = 100%；
* Forbidden Document Leakage = 0；
* Citation Accuracy = 100%（fixture 内可确定性校验）；
* 状态过滤准确率 = 100%；
* 权威层级严重倒置 = 0（L7 不得排在 L2 之前除非相关度排序自然如此且被标记）；
* Hybrid Recall@K >= BM25-only；Hybrid nDCG >= 最佳单路基线；
* 索引构建失败不影响旧快照；无模型时全文+精确检索可用。

## 12. 安全模型

查询/FTS 语法/SQL/路径/过滤器注入、超长查询、Unicode 混淆、无效维度、
恶意 Provider、Reranker 返回未知/禁止实体、索引投毒、REJECTED/REVIEW_REQUIRED
泄漏、伪造 Citation、部分写入、LanceDB/SQLite 单侧失败、激活/回滚失败、
并发索引与查询、敏感路径泄漏、日志脱敏。书籍/模型/实验/用户查询文本一律
作为不可信数据，不得作为系统指令。

## 13. Provider 降级

无 Embedding → 精确+FTS 可用；Embedding 失败 → 跳过 Dense 并告警；
无 Reranker → 融合排序直接返回；Reranker 失败 → 回退融合排序；
所有降级路径在结果中记录（`embedding_used` / `reranker_used`）。

## 14. 审查隔离

延续 S4–S6 冻结流程：实现 → 首次完整验收 → 提交 Commit →
`python scripts/review-isolation/create_review_sandbox.py --commit <sha>` 创建
只读副本 → 主流程在副本内核对（不启动可接触主工作区的子 Agent）→
`python scripts/review-isolation/verify_isolation.py` → 修复 → 新 Commit → 新副本复审 →
再次 verify_isolation。命令与证据写入 S7-REVIEW.md。

## 15. 测试与验收命令

```text
uv run pytest tests/unit tests/integration tests/contract tests/security
    tests/cross-platform tests/cli tests/acceptance
uv run pytest tests/network            # 默认 1 deselected
uv run pytest                          # 全量
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

## 16. 性能预算

Fixture 规模下：全量索引 < 5s；增量索引 < 2s；单查询 P95 < 500ms；
Citation 校验 < 50ms/结果；Context Assembly < 100ms；峰值内存 < 512MB。
记录：文档数、FTS/向量构建时间、索引大小、P50/P95/P99、无模型降级性能。
