# S7 阶段结果：混合检索和检索评估

文档状态：S7 RESULT
阶段：S7 混合检索和检索评估
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5.2、5.3、7.2、10 节；
`MILESTONES.md` S7 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S6-RESULT/S6-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S6 Commit `43925e7` / Tag `aes-s6-accepted`（已验收；S7 未修改任何已冻结契约）
日期：2026-08-02

## 1. 目标

建立针对 Source Block、Knowledge Atom、Experiment、Standard Rule 与 Profile 的
权威感知混合检索系统，并用可重复的检索评估数据集验证召回、排序、引用与权限过滤
（详见 S7-PLAN §1）。S7 只返回检索结果与结构化引用，不产生项目审查结论；
未提前实现 S8 项目扫描/违规检测、S9 Runtime Evaluation、S10 Skill 工作流等。

## 2. 完成内容

### 2.1 检索子系统（aes-knowledge.retrieval，22 个模块）

```text
packages/aes-knowledge/src/aes_knowledge/retrieval/
├── projection.py     8 类对象投影（p1）+ 稳定内容哈希
├── tokenizer.py      CJK 字符级切词 + FTS 安全引号 + 停用词/意图词过滤（cjk-char-v1）
├── fts5.py           每快照独立 FTS5 表，BM25 字段加权，稀疏索引注册
├── vector.py         VectorStore 接口 + LanceDB（默认）+ 本地确定性降级（阈值 0.15）
├── embedding.py      EmbeddingProvider 适配 + Deterministic 词法 n-gram（1024 维）
├── reranker.py       RerankerProvider 适配 + DeterministicReranker + 失败回退
├── query.py          确定性 Query Analyzer（11 类查询，精确 ID 识别，注入安全）
├── fusion.py         RRF（rrf-v1，保留各路排名与分数）
├── filtering.py      L0–L8 权威/状态/类型/证据/Profile/Snapshot/Release 确定性过滤
├── citation.py       Citation 生成 + 来源 Block 存在性/位置/哈希校验（治理引用规则）
├── context.py        Context Assembler（正式规则→已接受知识→实验证据→原始来源，预算截断）
├── index.py          Index Manager（BUILDING/READY/PARTIAL/FAILED/SUPERSEDED/ARCHIVED，
│                     增量复用、Full Rebuild、激活、回滚、验证、失败清理）
├── retrieval.py      RetrievalService（exact+sparse+dense+RRF+rerank+filter+citation+run）
├── evaluation/       数据集加载（DS- 契约）、13 项指标、5 条基线对比、报告
└── storage/          17 张表 ORM + RetrievalRepository
```

### 2.2 数据表与迁移（Alembic 0007）

`search_documents`、`search_document_sources`、`search_projections`、
`search_index_snapshots`、`search_index_members`、`sparse_index_metadata`、
`dense_index_metadata`、`retrieval_configs`、`search_runs`、`search_results`、
`search_citations`、`retrieval_datasets`、`retrieval_cases`、
`retrieval_relevance_labels`、`retrieval_eval_runs`、`retrieval_metrics`、
`retrieval_diagnostics`（17 张）。升级/降级（0007→0006）/往返/备份/幂等测试通过；
S1–S6 表零改动；向量只存 LanceDB/本地文件，SQLite 只存元数据与哈希；
READY Snapshot、Search Run、Eval Run 历史只增不覆盖。

### 2.3 CLI（aes knowledge / aes retrieval）

```text
aes knowledge index / index-status / index-activate / index-rollback
aes knowledge search [--type --status --profile --include-candidates
                      --include-deprecated --snapshot --release --mode --format json]
aes knowledge context / cite / index-validate
aes retrieval dataset list / dataset inspect / evaluate / compare / report
```

冻结命令 `aes knowledge search` 未更名；新增命令按 S7 需求实现；
检索命令支持 Terminal 与 JSON，过滤参数显式，无模糊 `--yes` 绕过。

### 2.4 契约（本阶段无 ADR，零冻结契约修改）

`git diff 43925e7..a095fd7` 只含 S7 实现、测试、S7-PLAN、uv.lock（lancedb 依赖）；
`schemas/`、`MILESTONES.md`、`AGENTS.md`、`module-dependencies.yaml`、
`evidence-edges.yaml`、`docs/architecture/` 零改动；21 个公共 Schema 数量不变；
`evaluation-dataset.schema.yaml`（DS-[0-9]+）与 `evaluation-result.schema.yaml`
按冻结契约测试。检索文档是派生数据（可从事实层完全重建），不是唯一事实来源。

## 3. 环境与依赖

* 新增依赖：lancedb 0.36.0（含 numpy/pyarrow/pylance 间接依赖），uv.lock 更新；
* 无网络测试（默认排除）、无真实模型；Embedding/Reranker 使用确定性离线 Provider；
  LanceDB 为本地派生索引；真实 ai-agent-book 检索测试默认不执行；
* uv 缓存环境问题同前（`$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`，非产品缺陷）。

## 4. 测试命令与结果（最终状态）

Projection 版本 p1；Tokenizer cjk-char-v1；Embedding deterministic-1024；
Reranker deterministic（仅 hybrid-rerank 基线）；Index Snapshot
`SNAP-64543EFAB169`（验收内）；Dataset DS-7001 v1.0.0（19 cases）。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 48 packages（lancedb 入栈） |
| `pytest tests/unit -k retrieval` | 0 | 55 passed |
| `pytest tests/integration/test_retrieval_*` | 0 | 29 passed |
| `pytest tests/security/test_retrieval_security.py` | 0 | 12 passed |
| `pytest tests/cross-platform/test_retrieval_cross_platform.py` | 0 | 5 passed |
| `pytest tests/contract/test_s7_contracts.py` | 0 | 8 passed |
| `pytest tests/cli/test_retrieval_cli.py` | 0 | 5 passed |
| `pytest tests/acceptance/test_s7_acceptance.py` | 0 | 1 passed |
| `pytest`（全量） | 0 | 671 passed，5 skipped，1 deselected |
| `aes-dev validate-schemas` | 0 | [OK] |
| `aes-dev validate-doc-links` | 0 | [OK] |
| `aes-dev validate-architecture` | 0 | [OK] |
| `aes-dev validate-milestones` | 0 | [OK] |
| `aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（5 项，全部为既有 Windows 符号链接权限问题）

```text
tests/security -k symlink（5 skipped）：Windows 上符号链接创建需管理员权限，
保留补跑命令：uv run pytest tests/security -k symlink -v
```

### deselected（1 项）

`tests/network`：真实 ai-agent-book 网络测试默认不执行（`-m "not network"`）。

## 5. 检索评估指标（DS-7001，top_k=10，Index Snapshot 验收内）

| 基线 | Recall@K | MRR | nDCG@K | CitationAcc | Forbidden | ExactAcc | FilterAcc |
| --- | --- | --- | --- | --- | --- | --- | --- |
| exact-only | 0.105 | 0.105 | 0.105 | 1.000 | 0 | 1.000 | 1.000 |
| bm25-only | 0.842 | 0.432 | 0.530 | 1.000 | 0 | 1.000 | 1.000 |
| dense-only | 0.895 | 0.433 | 0.546 | 1.000 | 0 | 1.000 | 1.000 |
| bm25+dense RRF | 0.947 | 0.485 | 0.597 | 1.000 | 0 | 1.000 | 1.000 |

质量门禁：Exact Lookup Accuracy=100%；Forbidden Leakage=0；Citation Accuracy=100%；
状态过滤准确率=100%；权威层级严重倒置=0（评估 authority-ordering case 通过）；
Hybrid Recall@K=0.947 ≥ BM25-only=0.842；Hybrid nDCG=0.597 ≥ 最佳单路
dense-only=0.546；索引构建失败不影响旧快照；无模型时精确+FTS 可用。

## 6. 性能基线（本地 Fixture：60 文档 / 61 向量行）

| 指标 | 值 |
| --- | --- |
| 全量索引时间 | 709 ms |
| 增量索引时间 | 360 ms |
| 单查询 P50 / P95 | 111 ms / 119 ms |
| 峰值内存 | 5.3 MB |
| SQLite 数据库大小 | 2.27 MB（含全量 fixture 数据） |
| 文档类型计数 | SOURCE_BLOCK 35 / KNOWLEDGE_ATOM 11 / PROFILE 10 / STANDARD_RULE 3 / RULE_CANDIDATE 1 |

## 7. 安全与边界

* FTS/SQL/路径/过滤器注入、Prompt Injection、REJECTED/REVIEW_REQUIRED/REMOVED
  泄漏、伪造 Citation、恶意 Reranker/Embedding、维度投毒、并发查询、
  索引部分写入失败均测试覆盖；书籍/模型/实验/用户查询文本一律作为不可信数据；
* 产品代码无硬编码本机路径（扫描 0 命中）；绝对本地路径不进入索引；
* 未实现 S8–S10 符号（扫描 0 命中）；无 `shell=True`、无 subprocess。

## 8. 结论

S7 全部验收通过：精确规则号检索、中文语义检索、章节完整获取、引用正确率、
Recall@K/MRR/nDCG 可复现；S0–S6 全量回归通过；无阻断问题。
