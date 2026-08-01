# AES Lab 系统架构（SYSTEM ARCHITECTURE）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 4、5、6 节  
机器校验：`uv run aes-dev validate-architecture`（数据源：`registry/architecture/module-dependencies.yaml`、`registry/architecture/pipelines.yaml`）

## 1. 架构总览

系统采用分层架构，自底向上：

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

基础层（foundation）：`aes-core`、`aes-storage` 为所有上层模块提供内核能力。

## 2. 模块清单与职责

### 2.1 foundation（基础层）

| 模块 | 职责 |
| --- | --- |
| aes-core | 配置、错误模型、事件总线、日志、Provider 接口、插件系统、工具函数。 |
| aes-storage | SQLite（事实来源）、FTS5、Alembic 迁移、文件事务、备份恢复、LanceDB 索引管理。 |

### 2.2 book-kernel（Book Kernel 层）

| 模块 | 职责 |
| --- | --- |
| aes-book | `ai-agent-book` 镜像、快照、Markdown AST 编译、Source Block、实验链接解析。 |
| aes-knowledge | 知识原子提取（确定性 + 模型辅助）、Review Queue、知识索引。 |
| aes-experiments | 实验自动发现、Manifest、状态导入、Runner、Evidence Artifact。 |

### 2.3 evidence-kernel（Evidence Kernel 层）

| 模块 | 职责 |
| --- | --- |
| aes-evidence | 证据图谱节点/边、追溯 API、证据等级管理。 |

### 2.4 standards-kernel（Standards Kernel 层）

| 模块 | 职责 |
| --- | --- |
| aes-standards | 候选规则、规则审核、晋升、Profile、豁免、版本、规则迁移。 |

### 2.5 project-governance（项目治理层）

| 模块 | 职责 |
| --- | --- |
| aes-inspector | Detector 插件、Project Inventory、Profile 推荐、项目扫描。 |
| aes-validator | 静态校验、校验证据、REVIEW_REQUIRED、多格式报告（Terminal/JSON/Markdown/HTML/SARIF）、CI 退出码。 |
| aes-evaluation | 隔离 Runner、Evaluation Dataset、工具/RAG/多轮/安全/性能评估、语义审查、成本记录。 |
| aes-migration | 改造计划、Git Worktree 应用、对比、回滚。 |

### 2.6 workflow-skills（工作流与 Skills 层）

| 模块 | 职责 |
| --- | --- |
| aes-workflows | Workflow Definition、编排、触发与门禁。 |
| aes-skills | Skill 源维护、Skill Compiler、Skill Validation、Trigger/Result Evals。 |

### 2.7 integration（集成层）

| 模块 | 职责 |
| --- | --- |
| aes-mcp | MCP Server（STDIO + 本地 Streamable HTTP）、工具注册、安全网关。 |
| aes-adapters | 各 Coding Agent 适配、能力检测、安装/卸载/备份/恢复、降级输出。 |

### 2.8 local-runtime（本地运行层）

| 模块 | 职责 |
| --- | --- |
| aes-api | 本地 FastAPI API（仅 127.0.0.1），聚合各领域能力。 |
| aes-cli | Typer CLI，暴露完整 `aes` 命令面。 |
| aes-updater | 更新检查、Bundle 应用、版本锁定、回滚。 |
| web（目录） | React + TypeScript + Vite Web 管理界面。 |

## 3. 模块依赖方向

依赖规则：

1. 模块只允许依赖同层或更早层模块；
2. 依赖图必须是 DAG（无环）；
3. `aes-core` 与 `aes-storage` 不依赖任何业务模块；
4. 聚合层（`aes-api`、`aes-cli`）允许依赖全部下层模块；
5. 依赖方向由 `registry/architecture/module-dependencies.yaml` 固化并由校验器强制执行。

当前 18 个模块依赖方向无环（由 `validate-architecture` 拓扑校验保证）。

## 4. Monorepo 结构

```text
aes-lab/
├── pyproject.toml / uv.lock
├── README.md / LICENSE / NOTICE / THIRD_PARTY_NOTICES.md / AGENTS.md
├── packages/（18 个模块包 + aes-dev 开发工具）
├── web/aes-admin-web/
├── standards/{rules,profiles,schemas,migrations,exceptions}/
├── workflows/{definitions,schemas}/
├── skills/{source,extensions,compiled}/
├── adapters/{claude-code,codex,github-copilot,cursor,gemini-cli,generic-agent-skills,agents-md,mcp-only,cli-only}/
├── knowledge/{source-definitions,curated,evaluation-datasets,schemas}/
├── experiments/{manifests,runners,fixtures,schemas}/
├── templates/ installer/ registry/
├── docs/{architecture,product,adr,licenses,development}/
├── tests/{unit,integration,contract,acceptance,security,cross-platform,fixtures}/
└── reports/stages/
```

`aes-dev` 是独立开发工具包（不属于产品运行时），承担契约与架构的机器校验。

## 5. 技术选型

后端：Python 3.12+、uv workspace、Typer、Pydantic v2、FastAPI、SQLAlchemy 2、Alembic、PyYAML、JSON Schema、Jinja2、Rich、pytest、Ruff、mypy 或 pyright。

存储：SQLite（事实来源）+ FTS5、LanceDB（可重建派生索引）、本地文件系统（Git 快照、原始文档、实验产物、报告、更新包、备份）。证据图谱采用 SQLite 节点表/边表实现，不强制引入 Neo4j。

Web UI：React、TypeScript、Vite，仅监听 127.0.0.1。

模型：通过 Provider 接口隔离（EmbeddingProvider、RerankerProvider、ExtractionModelProvider、SemanticReviewProvider）；支持本地 Sentence Transformers、Ollama、OpenAI-compatible API；模型不是安装核心功能的强制依赖。

## 6. 核心处理链路（数据流）

```text
Book → Knowledge → Evidence → Standard → Workflow → Skill → Validator → Project Improvement
```

由 `registry/architecture/pipelines.yaml` 固化，`validate-architecture` 校验起止与顺序。

另有三条派生链路：

* 上游更新链路：新 Commit → 新快照 → Diff → 知识/实验 Diff → 影响分析 → 派生索引 → 回归 → 人工批准；
* 项目治理链路：Inspect → Baseline → Validate → Evaluate → Gap Analysis → Migration Plan → 批准 → Worktree 分阶段应用 → 对比 → 提交 → 批准；
* 适配链路：检测能力 → 选择输出形态 → 安装 → 验证 → 备份/恢复。

## 7. 横切能力

* 配置：分层（默认值 / 用户配置 / 项目配置 / 环境变量），静默覆盖用户配置被禁止；
* 事件总线：来源同步、知识审核、实验完成、规则晋升、更新等事件；
* 日志与错误模型：结构化日志；REVIEW_REQUIRED 与确定性失败分离；
* 安全：路径白名单、默认只读、人工批准写操作（详见 SECURITY-MODEL.md）；
* 可追溯：所有规范、Skill、校验结果可追溯到原文（详见 EVIDENCE-MODEL.md）。

## 8. 架构不变量（Invariants）

1. 依赖图无环且不反向依赖上层；
2. Book Kernel（aes-book/aes-knowledge/aes-experiments）是核心组成，处理链路以 aes-book 开头；
3. 处理链路完整：以 aes-book 开头、以 aes-migration（Project Improvement）结尾；
4. SQLite 是唯一事实来源；LanceDB 只保存可重建派生数据；
5. 模型生成内容不直接进入正式规范；
6. 上游更新不自动修改稳定规范/MUST/正式工作流/发布门禁/项目锁定；
7. 无模型时核心功能可用（模型可选原则）；
8. 所有公共契约（Schema）可独立加载与版本化。

以上不变量由 `validate-architecture`、`validate-traceability-model` 与 `tests/contract` 机器强制。
