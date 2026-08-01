# AES Lab 最终产品与开发方案

文档状态：FROZEN BASELINE  
文档优先级：最高  
适用范围：S0—S13 全部开发阶段

本文件定义 AES Lab 的最终产品范围、系统架构、核心领域模型、
技术选型、阶段交付和最终验收要求。

任何 Coding Agent、开发者、审查 Agent 和阶段实施计划均不得自行
缩减、替换或重新解释本文件中的最终产品目标。

如其他文档与本文件冲突：
1. 已通过 ADR 正式修改的决策优先；
2. 否则以本文件为准。

# AES Lab 最终 Coding Agent 开发方案

## 1. 产品定义

### 1.1 产品名称

暂定名称：

**AES Lab — Agent Engineering Standard Laboratory**

全称：

**Agent Engineering Standard and Experiment Platform**

中文名称：

**Agent 工程规范与实验平台**

### 1.2 产品定位

AES Lab 是一套个人使用、开源、本地单机运行的 Agent 工程研究平台。

它将 `ai-agent-book` 中的正文、工程原则、实验、案例和反模式，持续转换为：

1. 可追溯的 Agent 工程知识；
2. 可执行的 Agent 工程规范；
3. 可运行的实验和评估基线；
4. 可复用的 Agent Skills；
5. 可执行的项目校验规则；
6. 可用于旧项目改造的工程建议；
7. 可接入不同 Coding Agent 的 MCP、Skill、规则和 CLI 能力。

产品的核心不是普通 RAG，而是：

```text
Book
→ Knowledge
→ Evidence
→ Standard
→ Workflow
→ Skill
→ Validator
→ Project Improvement
```

正式定义为：

> 一个将 Agent 工程知识编译为可执行规范和开发能力的本地研究平台。

---

## 2. 产品边界

### 2.1 必须支持

* `ai-agent-book` 版本化镜像；
* Markdown、代码、表格、图片引用和实验信息解析；
* 知识原子提取；
* 工程模式和反模式提取；
* 实验证据管理；
* 候选规范生成；
* 规范人工审核和晋升；
* Profile 组合；
* 项目扫描；
* 静态校验；
* 动态评估；
* 可选语义审查；
* 项目合规报告；
* 旧项目改造计划；
* 通用 Agent Skills；
* Claude Code、Codex、GitHub Copilot、Cursor、Gemini CLI 适配；
* MCP Server；
* 本地 CLI；
* 本地 Web 管理界面；
* 一键安装；
* 增量更新；
* 版本锁定；
* 更新回滚；
* Windows、Linux、macOS 支持。

### 2.2 明确不建设

* 云端 SaaS；
* 多租户；
* 团队权限系统；
* 商业支付；
* 在线插件市场；
* 企业 SSO；
* 云端托管知识库；
* 自动执行不可信项目脚本；
* 无人工控制的大规模代码改造；
* 自动把书中观点升级为强制规范；
* 强制依赖某个模型或某个 Agent 框架。

---

## 3. 许可证与发布

AES Lab 自身采用：

```text
Apache License 2.0
```

原因：

* 与 `ai-agent-book` 主仓库许可证兼容；
* 允许个人研究、修改和再发布；
* 允许未来被其他开源 Agent 工具集成；
* 保留专利授权和 NOTICE 机制。

必须包含：

```text
LICENSE
NOTICE
THIRD_PARTY_NOTICES.md
docs/licenses/
```

所有外部实验仓库单独记录：

```yaml
source_repository:
source_commit:
license:
license_file:
redistribution_allowed:
local_clone_allowed:
included_in_distribution:
```

未确认许可证的外部仓库不得打包进 AES Lab 安装包。

---

## 4. 最终系统架构

```text
┌──────────────────────────────────────────────────────┐
│                     AES Lab                           │
├──────────────────────────────────────────────────────┤
│  Book Kernel                                         │
│  ai-agent-book 镜像、解析、知识提取、实验登记          │
├──────────────────────────────────────────────────────┤
│  Evidence Kernel                                     │
│  原文、知识、实验、规则、Skill、校验器之间的追溯关系   │
├──────────────────────────────────────────────────────┤
│  Standards Kernel                                    │
│  规范、Profile、证据等级、豁免、版本和晋升机制         │
├──────────────────────────────────────────────────────┤
│  Project Governance                                  │
│  Inspect、Validate、Evaluate、Audit、Migrate          │
├──────────────────────────────────────────────────────┤
│  Workflow and Skills                                 │
│  通用工作流、Skill Compiler、Skill Evals             │
├──────────────────────────────────────────────────────┤
│  Integration                                         │
│  MCP、Claude、Codex、Copilot、Cursor、Gemini Adapter  │
├──────────────────────────────────────────────────────┤
│  Local Runtime                                       │
│  CLI、API、Web UI、Installer、Updater、Rollback       │
└──────────────────────────────────────────────────────┘
```

---

## 5. 最终技术选型

### 5.1 后端

```text
Python 3.12+
uv workspace
Typer
Pydantic v2
FastAPI
SQLAlchemy 2
Alembic
PyYAML
JSON Schema
Jinja2
Rich
pytest
Ruff
mypy 或 pyright
```

### 5.2 本地数据存储

默认不要求 Docker。

```text
SQLite
├── 系统配置
├── 来源元数据
├── 知识元数据
├── 证据关系
├── 规范
├── Profile
├── 实验状态
├── 项目报告
└── FTS5 全文索引

LanceDB
└── 本地向量索引

本地文件系统
├── Git 快照
├── 原始文档
├── 实验产物
├── 报告
├── 更新包
└── 备份
```

SQLite 是系统事实来源。

LanceDB 是可重建的派生索引，不保存唯一事实。

证据图谱第一版和最终本地版均采用 SQLite 的节点表和边表实现，不强制引入 Neo4j。

### 5.3 本地模型和远程模型

模型能力必须通过 Provider 接口隔离：

```text
EmbeddingProvider
RerankerProvider
ExtractionModelProvider
SemanticReviewProvider
```

支持：

* 本地 Sentence Transformers；
* Ollama；
* OpenAI-compatible API；
* 后续其他 Provider 插件。

推荐默认配置：

```text
Embedding：BAAI/bge-m3
Reranker：BAAI/bge-reranker-v2-m3
```

模型不得成为安装核心功能的强制依赖。

没有模型时，平台仍应支持：

* 原文镜像；
* AST 解析；
* 全文检索；
* 规则查询；
* 静态校验；
* CLI；
* Skill；
* MCP。

语义提取、向量检索和语义审查在 Provider 配置后启用。

### 5.4 Web UI

```text
React
TypeScript
Vite
本地 FastAPI API
```

只监听：

```text
127.0.0.1
```

默认不得暴露公网端口。

---

## 6. Monorepo 最终结构

```text
aes-lab/
├── pyproject.toml
├── uv.lock
├── README.md
├── LICENSE
├── NOTICE
├── THIRD_PARTY_NOTICES.md
├── AGENTS.md
│
├── packages/
│   ├── aes-core/
│   ├── aes-cli/
│   ├── aes-storage/
│   ├── aes-book/
│   ├── aes-knowledge/
│   ├── aes-evidence/
│   ├── aes-experiments/
│   ├── aes-standards/
│   ├── aes-inspector/
│   ├── aes-validator/
│   ├── aes-evaluation/
│   ├── aes-workflows/
│   ├── aes-skills/
│   ├── aes-mcp/
│   ├── aes-adapters/
│   ├── aes-migration/
│   ├── aes-updater/
│   └── aes-api/
│
├── web/
│   └── aes-admin-web/
│
├── standards/
│   ├── rules/
│   ├── profiles/
│   ├── schemas/
│   ├── migrations/
│   └── exceptions/
│
├── workflows/
│   ├── definitions/
│   └── schemas/
│
├── skills/
│   ├── source/
│   ├── extensions/
│   └── compiled/
│
├── adapters/
│   ├── claude-code/
│   ├── codex/
│   ├── github-copilot/
│   ├── cursor/
│   ├── gemini-cli/
│   ├── generic-agent-skills/
│   ├── agents-md/
│   ├── mcp-only/
│   └── cli-only/
│
├── knowledge/
│   ├── source-definitions/
│   ├── curated/
│   ├── evaluation-datasets/
│   └── schemas/
│
├── experiments/
│   ├── manifests/
│   ├── runners/
│   ├── fixtures/
│   └── schemas/
│
├── templates/
├── installer/
├── registry/
├── docs/
│   ├── architecture/
│   ├── product/
│   ├── adr/
│   ├── licenses/
│   └── development/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   ├── acceptance/
│   ├── security/
│   ├── cross-platform/
│   └── fixtures/
│
└── reports/
    └── stages/
```

---

## 7. ai-agent-book 核心处理方案

### 7.1 Source Mirror

AES Lab 不直接依赖 GitHub `main` 分支运行。

同步时生成不可变快照：

```text
~/.aes/sources/ai-agent-book/
├── snapshots/
│   └── <commit-sha>/
├── mirrors/
├── manifests/
├── licenses/
└── current.json
```

每个快照记录：

```yaml
source_id: ai-agent-book
repository:
branch:
commit_sha:
sync_time:
canonical_language: zh-CN
canonical_path: book/
license:
file_count:
chapter_count:
experiment_count:
external_repository_count:
content_hash:
parser_version:
```

规则：

1. 中文 `book/` 是默认权威正文；
2. 翻译版本默认不进入主索引；
3. 翻译版本可以作为可选语言索引；
4. 实验数量必须动态发现，不能硬编码为 95；
5. `EXPERIMENT_STATUS.md` 必须单独解析；
6. “源码存在”和“实验完成”必须是两个字段；
7. 外部仓库默认只登记，不自动克隆；
8. 克隆外部仓库前检查许可证；
9. 所有来源固定 Commit；
10. 上游更新不能直接覆盖当前知识快照。

### 7.2 Book Compiler

使用 Markdown AST，不使用固定 Token 粗切分。

解析：

* 章节；
* 标题层级；
* 段落；
* 列表；
* 表格；
* 代码块；
* 引用；
* 链接；
* 图片引用；
* SVG 文件；
* 公式；
* 脚注；
* 实验描述；
* 外部仓库映射。

生成稳定 Source Block：

```yaml
source_block_id:
source_id:
snapshot_id:
file_path:
heading_path:
block_type:
ordinal:
raw_content:
normalized_content:
content_hash:
previous_block_id:
next_block_id:
parent_block_id:
source_location:
```

稳定 ID 不依赖数据库自增值。

推荐形式：

```text
AAB:<commit>:<file>:<heading-hash>:<ordinal>
```

### 7.3 Knowledge Atomizer

从 Source Block 生成以下知识原子：

* Concept；
* Principle；
* Pattern；
* AntiPattern；
* DecisionGuide；
* Procedure；
* Checklist；
* Metric；
* Constraint；
* FailureMode；
* ExperimentClaim；
* EvidenceClaim；
* OpenQuestion。

每个知识原子必须包含：

```yaml
knowledge_id:
type:
title:
statement:
description:
applies_to:
preconditions:
recommended_actions:
prohibited_actions:
limitations:
exceptions:
source_blocks:
generation_method:
model_provider:
model_version:
prompt_version:
review_status:
confidence:
content_hash:
```

知识原子状态：

```text
GENERATED
→ REVIEW_REQUIRED
→ ACCEPTED
→ REJECTED
→ SUPERSEDED
```

模型生成内容不得直接进入正式规范。

### 7.4 Evidence Graph

建立以下节点：

```text
SourceSnapshot
SourceFile
SourceBlock
KnowledgeAtom
Experiment
ExperimentRun
EvidenceArtifact
RuleCandidate
StandardRule
Profile
ValidatorCheck
Workflow
Skill
ProjectFinding
MigrationAction
```

建立以下边：

```text
CONTAINS
DERIVED_FROM
SUPPORTS
CONTRADICTS
VERIFIES
PARTIALLY_VERIFIES
INVALIDATES
IMPLEMENTS
USED_BY
APPLIES_TO
VIOLATES
REMEDIATED_BY
SUPERSEDES
```

必须支持从任何项目问题追溯到：

```text
项目文件
→ 校验器
→ AES 规则
→ 知识原子
→ 书籍原文
→ 实验
→ 实验结果
```

### 7.5 Standards Compiler

知识原子首先编译成 Rule Candidate：

```yaml
candidate_id:
title:
proposed_level:
applies_to:
rationale:
verification_strategy:
remediation:
source_knowledge:
source_experiments:
evidence_level:
review_status:
```

证据等级：

```text
E0：仅有原文观点
E1：原文有完整论证或多个来源支持
E2：有实验设计或案例支持
E3：AES 本地复现实验通过
E4：在多个真实 Agent 项目验证
```

晋升规则：

```text
E0：只能作为知识或 MAY
E1：可成为 SHOULD 候选
E2：可进入 EXPERIMENTAL
E3：可成为 STABLE SHOULD
E4：可讨论升级为通用 MUST
```

安全类确定性规则允许单独走安全晋升流程。

### 7.6 Experiment Registry

自动发现并登记全部实验，不硬编码数量。

每个实验记录：

```yaml
experiment_id:
chapter:
title:
source_snapshot:
source_path:
external_repository:
external_commit:
license:
purpose:
hypotheses:
inputs:
environment:
dependencies:
hardware:
credentials:
execution_protocol:
metrics:
acceptance_gates:
upstream_status:
aes_status:
last_run:
evidence_artifacts:
```

实验状态：

```text
DISCOVERED
REGISTERED
DEPENDENCY_BLOCKED
READY
RUNNING
PASSED
FAILED
PARTIAL
NOT_REPRODUCIBLE
SKIPPED
```

禁止根据以下条件判断实验通过：

* 目录存在；
* 依赖安装成功；
* Import 成功；
* Smoke Test 成功；
* README 声称可运行。

实验必须有真实验收门禁和结果证据。

### 7.7 上游更新

同步流程：

```text
获取新 Commit
→ 创建新快照
→ 文件 Diff
→ AST Block Diff
→ Knowledge Diff
→ Experiment Diff
→ Impact Analysis
→ 更新派生索引
→ 运行回归测试
→ 等待人工批准
```

上游更新自动允许：

* 新建原始快照；
* 更新全文和向量索引；
* 生成候选知识差异；
* 生成影响报告。

上游更新禁止自动：

* 修改稳定规范；
* 修改 MUST 等级；
* 修改 Skill 正式工作流；
* 修改 Validator 发布门禁；
* 改变已有项目锁定版本。

---

## 8. 规范体系

规范领域：

```text
AES-100 项目基础
AES-200 Agent 架构
AES-300 上下文工程
AES-400 记忆与知识库
AES-500 工具与 MCP
AES-600 安全与权限
AES-700 评估
AES-800 可观测性
AES-900 性能与成本
AES-1000 部署与运行
AES-1100 持续进化
AES-1200 多 Agent
AES-1300 Coding Agent Harness
AES-1400 多模态与实时交互
```

规则等级：

```text
MUST
MUST_NOT
SHOULD
SHOULD_NOT
MAY
```

规则状态：

```text
DRAFT
PROPOSED
EXPERIMENTAL
STABLE
DEPRECATED
REMOVED
```

验证类型：

```text
STATIC
RUNTIME
SEMANTIC
MANUAL
COMPOSITE
```

无法确定的问题必须返回：

```text
REVIEW_REQUIRED
```

不得伪装成确定性失败。

---

## 9. Profile

至少支持：

```text
base-agent
conversational-agent
rag-agent
tool-agent
workflow-agent
coding-agent
realtime-agent
multimodal-agent
multi-agent
high-risk-agent
```

项目可以组合 Profile：

```yaml
profiles:
  - base-agent
  - rag-agent
  - tool-agent
```

Profile 负责：

* 启用适用规则；
* 配置规则参数；
* 添加专属评估；
* 选择适用 Skills；
* 选择适用改造模板。

Profile 不得取消基础安全 MUST 规则。

---

## 10. 项目治理能力

最终 CLI：

```bash
aes setup
aes doctor
aes ui

aes source add
aes source sync
aes source diff
aes source status

aes book compile
aes book inspect

aes knowledge build
aes knowledge search
aes knowledge review
aes knowledge trace

aes experiment discover
aes experiment prepare
aes experiment run
aes experiment report

aes standard candidates
aes standard review
aes standard promote
aes standard validate
aes standard diff

aes project init
aes project inspect
aes project audit
aes project compare

aes evaluate
aes release-gate

aes migrate plan
aes migrate apply
aes migrate verify
aes migrate rollback

aes skills build
aes skills validate
aes skills install
aes skills test

aes tools detect
aes tools integrate
aes tools status
aes tools uninstall

aes mcp serve

aes update check
aes update apply
aes update rollback
aes project upgrade
```

---

## 11. Skills 体系

通用 Skill：

```text
aes-init-agent-project
aes-plan-agent-project
aes-audit-agent-project
aes-review-agent-architecture
aes-review-context-engineering
aes-review-memory-rag
aes-review-tools-mcp
aes-review-security
aes-bootstrap-evaluation
aes-review-observability
aes-optimize-performance
aes-review-multi-agent
aes-migrate-agent-project
aes-release-gate
aes-reproduce-book-experiment
aes-distill-project-experience
```

Skill 的职责：

```text
选择工作流程
→ 调用 AES CLI
→ 调用 AES MCP
→ 获取规则和知识
→ 执行项目修改
→ 运行验证
→ 返回证据
```

Skill 不保存完整书籍正文。

Skill 不自行判断规则是否通过。

完成结果必须来自 Validator 或 Evaluation Result。

---

## 12. 开发工具适配

### 12.1 通用 Skill 源

所有 Skill 首先使用开放 Agent Skills 格式维护：

```text
skill-name/
├── SKILL.md
├── scripts/
├── references/
├── assets/
└── tests/
```

### 12.2 Adapter 能力模型

```yaml
supports_skills:
supports_skill_scripts:
supports_mcp_tools:
supports_mcp_resources:
supports_mcp_prompts:
supports_project_instructions:
supports_global_instructions:
supports_hooks:
supports_subagents:
supports_plugins:
supports_noninteractive:
supports_structured_output:
```

安装时先检测能力，再选择输出。

### 12.3 首批 Adapter

```text
Claude Code
Codex
GitHub Copilot
Cursor
Gemini CLI
Generic Agent Skills
AGENTS.md
MCP-only
CLI-only
```

### 12.4 降级策略

```text
原生 Skill + MCP + Hooks
    ↓
原生 Skill + MCP
    ↓
规则文件 + MCP
    ↓
AGENTS.md + MCP
    ↓
AGENTS.md + CLI
    ↓
CLI-only
```

不得因为某工具缺少 Hooks 就拒绝接入。

---

## 13. MCP Server

提供：

```text
aes_get_rule
aes_list_rules
aes_resolve_profiles
aes_search_knowledge
aes_get_source_block
aes_trace_evidence
aes_list_experiments
aes_get_experiment
aes_inspect_project
aes_validate_project
aes_run_evaluation
aes_generate_migration_plan
aes_compare_reports
aes_get_workflow
aes_get_template
aes_check_updates
```

MCP 安全要求：

* 路径白名单；
* 项目根目录限制；
* 禁止任意文件访问；
* 禁止任意命令执行；
* 工具参数校验；
* 超时；
* 并发限制；
* 审计日志；
* 写操作明确标记；
* 默认只读；
* 项目改造需用户批准。

---

## 14. 项目改造机制

已有项目改造流程：

```text
Inspect
→ Baseline
→ Validate
→ Evaluate
→ Gap Analysis
→ Migration Plan
→ User Approval
→ Git Worktree
→ Apply One Stage
→ Test
→ Compare
→ Commit
→ User Approval
```

自动修改必须：

* 使用 Git Worktree 或独立分支；
* 支持 dry-run；
* 每个阶段单独提交；
* 保存变更清单；
* 保存测试证据；
* 支持回滚；
* 不允许跳过项目原有测试；
* 不允许一次性改造全部问题。

---

## 15. 开发阶段

阶段拆分仅用于实施控制。每个阶段均直接实现最终模块。

### S0：产品契约与最终设计

交付：

* 产品需求；
* 系统架构；
* 领域模型；
* 安全模型；
* 存储模型；
* 更新模型；
* 兼容性矩阵；
* 全部公共 Schema；
* ADR；
* 阶段验收标准；
* Monorepo 骨架。

验收：

```bash
uv sync
uv run pytest tests/contract
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
```

### S1：核心运行时和本地存储

交付：

* 配置系统；
* 插件系统；
* SQLite；
* Alembic；
* 文件事务；
* 备份恢复；
* 事件总线；
* 日志；
* 错误模型；
* Provider 接口。

验收重点：

* 配置层级；
* 事务回滚；
* 路径安全；
* Windows、Linux、macOS；
* 数据库迁移。

### S2：ai-agent-book 镜像和来源治理

交付：

* Git Source Adapter；
* Commit 固定；
* Snapshot；
* License Manifest；
* Source Diff；
* 外部仓库登记；
* 增量同步。

验收重点：

* 固定 Fixture 仓库同步；
* 重复同步幂等；
* Commit 变更产生新快照；
* 不覆盖旧快照；
* 未知许可证不打包。

### S3：Book Compiler

交付：

* Markdown AST；
* Stable Block ID；
* 章节、表格、代码、引用、图片解析；
* Experiment Link Parser；
* Source Block 数据库。

验收重点：

* 同一 Commit 重复编译结果一致；
* 标题移动产生可解释 Diff；
* 代码块不被破坏；
* 所有 Block 可追溯至文件和位置。

### S4：Knowledge Atomizer 和 Evidence Graph

交付：

* 知识类型；
* 确定性提取；
* 模型辅助提取；
* Review Queue；
* Evidence Graph；
* Trace API。

验收重点：

* 所有接受知识均有来源；
* 模型生成内容标记 Provider 和 Prompt；
* 被拒绝知识不进入正式索引；
* 任意知识可追溯原文。

### S5：Experiment Registry 和 Harness

交付：

* 自动实验发现；
* Manifest；
* 状态导入；
* 外部依赖；
* 安全 Runner；
* Evidence Artifact；
* 实验报告。

验收重点：

* 实验数量动态发现；
* 目录存在不等于通过；
* Runner 不执行未批准脚本；
* 失败和部分完成被正确表示。

### S6：Standards Compiler 和规范治理

交付：

* Candidate Rule；
* Evidence Level；
* 规则审核；
* 晋升；
* Profile；
* 豁免；
* 版本；
* 规则迁移。

验收重点：

* 上游知识变化不自动修改稳定规范；
* E0 不得成为稳定 MUST；
* Profile 合并可预测；
* 豁免有期限和理由。

### S7：混合检索和检索评估

交付：

* SQLite FTS5；
* LanceDB；
* Embedding Provider；
* RRF；
* Reranker；
* Citation；
* Retrieval Dataset。

验收重点：

* 精确规则号检索；
* 中文语义检索；
* 章节完整获取；
* 引用正确率；
* Recall@K、MRR、nDCG。

### S8：Project Inspector 和静态 Validator

交付：

* Detector 插件；
* Project Inventory；
* Profile 推荐；
* Static Check；
* Evidence；
* Terminal、JSON、Markdown、HTML、SARIF 报告。

验收重点：

* 多类 Fixture 项目；
* 文件和行号证据；
* 置信度；
* REVIEW_REQUIRED；
* CI 退出码。

### S9：Runtime Evaluation 和 Semantic Review

交付：

* 隔离 Runner；
* Evaluation Dataset；
* Tool、RAG、多轮、安全、性能评估；
* Semantic Reviewer Provider；
* 成本记录。

验收重点：

* 不启动未经批准项目；
* 可重置环境；
* 重复执行；
* 模型不可用时正确降级；
* 语义意见不伪装成确定性失败。

### S10：Workflow 和 Skill Compiler

交付：

* Workflow Definition；
* 通用 Skills；
* Tool Adapter Compiler；
* Skill Validation；
* Skill Trigger Evals；
* Skill Result Evals。

验收重点：

* Skill 可被正确发现；
* 不相关任务不误触发；
* 使用 Skill 后结果优于基线；
* Skill 不复制整套规范。

### S11：MCP 和开发工具 Adapter

交付：

* MCP STDIO；
* 本地 Streamable HTTP；
* Claude Code Adapter；
* Codex Adapter；
* Copilot Adapter；
* Cursor Adapter；
* Gemini CLI Adapter；
* Generic Adapter。

验收重点：

* 自动检测；
* 安装幂等；
* 配置备份；
* 卸载恢复；
* MCP 工具可调用；
* 各工具至少完成一项真实审查任务。

### S12：项目创建、审查和改造

交付：

* `aes new`；
* `aes audit`；
* Migration Plan；
* Worktree Apply；
* Release Gate；
* 前后对比。

验收重点：

* 新项目符合选定 Profile；
* 旧项目先建立基线；
* 改造失败可回滚；
* 业务测试不退化；
* 报告可追溯到书籍知识。

### S13：安装、更新、Web UI 和正式发布

交付：

* pipx 安装；
* Windows 安装脚本；
* macOS/Linux 安装脚本；
* 离线 Bundle；
* Updater；
* Project Lock；
* Web UI；
* 发布文档；
* 正式 Release。

验收重点：

* 全新机器安装；
* 离线安装；
* 更新；
* 回滚；
* 卸载；
* 三平台测试；
* 真实项目端到端测试；
* `ai-agent-book` 新快照升级演练。

---

## 16. 阶段控制协议

每个阶段执行：

```text
读取最终设计
→ 检查上一阶段结果
→ 输出实施计划
→ 实现
→ 单元测试
→ 集成测试
→ 安全测试
→ 阶段验收
→ 独立只读审查
→ 修复阻断问题
→ 再次验收
→ 生成 RESULT
→ 生成 REVIEW
→ Git Commit
→ Git Tag
→ 停止
→ 询问用户
```

Agent 必须询问：

```text
阶段 Sx 已全部验收通过。
是否进入阶段 Sy：<阶段名称>？
```

用户未明确同意前不得继续。

测试失败时不得询问进入下一阶段。

---

## 17. 阶段结果文件

每个阶段必须生成：

```text
reports/stages/Sx-PLAN.md
reports/stages/Sx-RESULT.md
reports/stages/Sx-REVIEW.md
```

RESULT 包含：

* 目标；
* 完成内容；
* 未完成内容；
* 文件清单；
* Schema 变化；
* 数据迁移；
* 测试命令；
* 测试结果；
* 性能指标；
* 安全检查；
* 跨平台检查；
* 已知风险；
* 技术债；
* 与最终架构偏差；
* 下一阶段前置条件。

---

## 18. Coding Agent 禁止事项

Coding Agent 不得：

1. 自行缩减最终产品；
2. 改成 MVP；
3. 跳阶段；
4. 未经用户同意进入下一阶段；
5. 用 Mock 结果证明端到端完成；
6. 把依赖安装成功当实验成功；
7. 把模型生成知识直接变成规范；
8. 把书籍更新直接同步到稳定规则；
9. 静默覆盖用户配置；
10. 执行未批准外部脚本；
11. 自动克隆所有外部仓库；
12. 无证据宣称任务完成；
13. 降低验收标准；
14. 把阻断问题简单留到以后；
15. 创建后续需要整体推翻的临时架构。

---

## 19. 最终完成标准

AES Lab 只有同时满足以下条件才算完成：

1. 一条命令完成本地安装；
2. 自动检测已安装 Coding Agent；
3. 一条命令完成适配；
4. 能固定并编译 `ai-agent-book` 快照；
5. 能发现并登记全部实验；
6. 能区分源码存在、实验可运行和实验已通过；
7. 能从原文生成可审核知识；
8. 能从知识生成候选规范；
9. 稳定规则可追溯到原文和实验；
10. 能扫描真实 Agent 项目；
11. 能生成带文件证据的报告；
12. 能生成分阶段改造计划；
13. 能在 Git Worktree 中安全执行改造；
14. 能对比改造前后结果；
15. Skills 能在多个开发工具中工作；
16. MCP 能提供规则、知识和校验能力；
17. 支持知识和规范增量更新；
18. 项目可锁定规范版本；
19. 更新失败可回滚；
20. Windows、Linux、macOS 通过验收；
21. 全程不依赖云端平台才能运行核心功能。
