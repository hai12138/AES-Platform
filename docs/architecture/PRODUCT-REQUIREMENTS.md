# AES Lab 产品需求（PRODUCT REQUIREMENTS）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）  
优先级：本文件是对最终方案第 1、2、3、19 节的结构化展开，不新增范围，不缩减范围。

## 1. 产品定义

**AES Lab — Agent Engineering Standard Laboratory**

中文名称：Agent 工程规范与实验平台。

一句话定义（与基线一致）：

> 一个将 Agent 工程知识编译为可执行规范和开发能力的本地研究平台。

核心价值链路（与基线一致，产品内核而非普通 RAG）：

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

## 2. 产品定位与边界

### 2.1 定位

* 个人使用的开源工具；
* 本地单机运行；
* Agent 工程研究与实验平台；
* Apache License 2.0；
* 将 `ai-agent-book` 作为产品内核持续编译为可执行规范与开发能力。

### 2.2 必须支持（功能范围）

1. `ai-agent-book` 版本化镜像（Commit 固定、不可变快照）；
2. Markdown、代码、表格、图片引用、实验信息解析；
3. 知识原子提取（概念、原则、模式、反模式等）；
4. 工程模式与反模式提取；
5. 实验证据管理；
6. 候选规范生成；
7. 规范人工审核与晋升；
8. Profile 组合；
9. 项目扫描；
10. 静态校验；
11. 动态评估；
12. 可选语义审查；
13. 项目合规报告；
14. 旧项目改造计划；
15. 通用 Agent Skills；
16. Claude Code、Codex、GitHub Copilot、Cursor、Gemini CLI 适配；
17. MCP Server（STDIO 与本地 Streamable HTTP）；
18. 本地 CLI；
19. 本地 Web 管理界面（仅 127.0.0.1）；
20. 一键安装；
21. 增量更新；
22. 版本锁定；
23. 更新回滚；
24. Windows、Linux、macOS 支持。

### 2.3 明确不建设（非目标）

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

## 3. 用户与使用场景

目标用户：个人 Agent 工程研究者、独立开发者、Agent 项目作者。

核心使用场景：

* SC-1：同步并固定 `ai-agent-book` 某 Commit，编译书籍知识；
* SC-2：按章节、主题检索带原文出处的知识与证据；
* SC-3：登记书籍实验，判断“源码存在 / 可运行 / 已通过”三态；
* SC-4：从知识原子审核候选规范并晋升稳定规则；
* SC-5：扫描真实 Agent 项目，生成带文件行号证据的合规报告；
* SC-6：对旧项目生成分阶段改造计划并在 Git Worktree 中执行；
* SC-7：将 Skill 与 MCP 接入本机 Coding Agent；
* SC-8：锁定项目规范版本，检查并应用平台更新，失败可回滚。

## 4. 功能需求

编号约定：`FR-<领域>-<序号>`。每条需求均可在最终方案中找到对应条款。

### 4.1 来源镜像（FR-SRC）

| 编号 | 需求 |
| --- | --- |
| FR-SRC-01 | 支持从 Git 来源同步 `ai-agent-book` 并生成不可变快照，固定 Commit。 |
| FR-SRC-02 | 快照记录 commit_sha、sync_time、canonical_language、canonical_path、license、content_hash 等元数据。 |
| FR-SRC-03 | 中文 `book/` 是默认权威正文；翻译版本默认不进入主索引，可作为可选语言索引。 |
| FR-SRC-04 | 实验数量必须动态发现，禁止硬编码数量。 |
| FR-SRC-05 | `EXPERIMENT_STATUS.md` 必须单独解析；“源码存在”与“实验完成”是两个字段。 |
| FR-SRC-06 | 外部仓库默认只登记不克隆；克隆前检查许可证。 |
| FR-SRC-07 | 上游更新不得直接覆盖当前知识快照；新 Commit 产生新快照。 |

### 4.2 书籍编译（FR-BOOK）

| 编号 | 需求 |
| --- | --- |
| FR-BOOK-01 | 使用 Markdown AST 编译，不使用固定 Token 粗切分。 |
| FR-BOOK-02 | 解析章节、标题层级、段落、列表、表格、代码块、引用、链接、图片引用、SVG、公式、脚注、实验描述、外部仓库映射。 |
| FR-BOOK-03 | 生成稳定 Source Block，稳定 ID 不依赖数据库自增值（推荐 `AAB:<commit>:<file>:<heading-hash>:<ordinal>`）。 |
| FR-BOOK-04 | 同一 Commit 重复编译结果一致；标题移动产生可解释 Diff；代码块不被破坏。 |

### 4.3 知识原子化（FR-KNOW）

| 编号 | 需求 |
| --- | --- |
| FR-KNOW-01 | 从 Source Block 生成 Concept、Principle、Pattern、AntiPattern、DecisionGuide、Procedure、Checklist、Metric、Constraint、FailureMode、ExperimentClaim、EvidenceClaim、OpenQuestion 共 13 类知识原子。 |
| FR-KNOW-02 | 每个知识原子记录来源 Block、生成方式、模型 Provider/版本/Prompt 版本、审核状态、置信度、内容哈希。 |
| FR-KNOW-03 | 知识原子状态机：GENERATED → REVIEW_REQUIRED → ACCEPTED / REJECTED / SUPERSEDED。 |
| FR-KNOW-04 | 模型生成内容不得直接进入正式规范；被拒绝知识不进入正式索引。 |

### 4.4 证据与追溯（FR-EVID）

| 编号 | 需求 |
| --- | --- |
| FR-EVID-01 | 建立 15 类证据节点与 13 类证据边（见 EVIDENCE-MODEL.md）。 |
| FR-EVID-02 | 支持从任何项目问题追溯：项目文件 → 校验器 → AES 规则 → 知识原子 → 书籍原文 → 实验 → 实验结果。 |
| FR-EVID-03 | 证据等级 E0–E4 全链路记录，晋升受等级门槛约束。 |

### 4.5 实验登记与运行（FR-EXP）

| 编号 | 需求 |
| --- | --- |
| FR-EXP-01 | 自动发现并登记全部实验；记录 11 态状态机。 |
| FR-EXP-02 | 目录存在、依赖安装成功、Import 成功、Smoke Test 成功、README 声称可运行均不得作为通过依据。 |
| FR-EXP-03 | 实验必须有真实验收门禁与结果证据（Evidence Artifact）。 |
| FR-EXP-04 | Runner 不执行未批准脚本；失败与部分完成必须正确表示。 |

### 4.6 规范体系（FR-STD）

| 编号 | 需求 |
| --- | --- |
| FR-STD-01 | 规范领域覆盖 AES-100 至 AES-1400 共 14 个领域。 |
| FR-STD-02 | 规则等级 MUST / MUST_NOT / SHOULD / SHOULD_NOT / MAY；状态 DRAFT / PROPOSED / EXPERIMENTAL / STABLE / DEPRECATED / REMOVED。 |
| FR-STD-03 | 验证类型 STATIC / RUNTIME / SEMANTIC / MANUAL / COMPOSITE。 |
| FR-STD-04 | 无法确定的问题返回 REVIEW_REQUIRED，不得伪装成确定性失败。 |
| FR-STD-05 | 知识原子先编译为 Rule Candidate，人工审核后晋升；E0 不得成为稳定 MUST。 |

### 4.7 Profile（FR-PROFILE）

| 编号 | 需求 |
| --- | --- |
| FR-PROFILE-01 | 至少支持 base-agent、conversational-agent、rag-agent、tool-agent、workflow-agent、coding-agent、realtime-agent、multimodal-agent、multi-agent、high-risk-agent。 |
| FR-PROFILE-02 | 项目可组合多个 Profile；Profile 启用规则、配置参数、添加评估、选择 Skills 与改造模板。 |
| FR-PROFILE-03 | Profile 不得取消基础安全 MUST 规则。 |

### 4.8 项目治理（FR-GOV）

| 编号 | 需求 |
| --- | --- |
| FR-GOV-01 | 提供 project inspect / audit / compare、evaluate、release-gate、migrate plan/apply/verify/rollback。 |
| FR-GOV-02 | 项目报告带文件与行号证据、置信度、REVIEW_REQUIRED 语义。 |
| FR-GOV-03 | 改造流程：Inspect → Baseline → Validate → Evaluate → Gap Analysis → Migration Plan → 用户批准 → Git Worktree → 分阶段应用 → 测试 → 对比 → 提交 → 用户批准。 |
| FR-GOV-04 | 自动修改必须支持 dry-run、单阶段提交、变更清单、测试证据、回滚；不允许跳过项目原有测试；不允许一次性改造全部问题。 |

### 4.9 Skills（FR-SKILL）

| 编号 | 需求 |
| --- | --- |
| FR-SKILL-01 | 提供 16 个通用 Skill（见 SKILLS-ARCHITECTURE.md）。 |
| FR-SKILL-02 | Skill 职责：选择工作流 → 调用 AES CLI/MCP → 获取规则与知识 → 执行修改 → 运行验证 → 返回证据。 |
| FR-SKILL-03 | Skill 不保存完整书籍正文；不自行判断规则是否通过；结果必须来自 Validator 或 Evaluation Result。 |

### 4.10 工具适配（FR-ADAPTER）

| 编号 | 需求 |
| --- | --- |
| FR-ADAPTER-01 | 首批适配 Claude Code、Codex、GitHub Copilot、Cursor、Gemini CLI、Generic Agent Skills、AGENTS.md、MCP-only、CLI-only。 |
| FR-ADAPTER-02 | 安装时先检测能力，再选择输出；支持能力模型 11 项布尔声明。 |
| FR-ADAPTER-03 | 支持降级阶梯，不得因缺少 Hooks 拒绝接入。 |

### 4.11 MCP（FR-MCP）

| 编号 | 需求 |
| --- | --- |
| FR-MCP-01 | 提供基线列出的 16 个 MCP 工具（aes_get_rule 等）。 |
| FR-MCP-02 | 满足 MCP 安全要求：路径白名单、项目根限制、默认只读、写操作标记、参数校验、超时、并发限制、审计日志、改造需批准。 |

### 4.12 CLI / UI / 安装 / 更新（FR-RUNTIME）

| 编号 | 需求 |
| --- | --- |
| FR-RUNTIME-01 | 提供基线列出的完整 `aes` CLI（setup、doctor、ui、source、book、knowledge、experiment、standard、project、evaluate、release-gate、migrate、skills、tools、mcp、update、project upgrade）。 |
| FR-RUNTIME-02 | Web UI 使用 React + TypeScript + Vite，仅监听 127.0.0.1，默认不暴露公网。 |
| FR-RUNTIME-03 | 一键安装、增量更新、版本锁定、更新回滚、离线 Bundle、pipx/三平台安装脚本。 |
| FR-RUNTIME-04 | 模型不得成为安装核心功能的强制依赖；无模型时仍支持镜像、AST 解析、全文检索、规则查询、静态校验、CLI、Skill、MCP。 |

## 5. 非功能需求

| 编号 | 需求 |
| --- | --- |
| NFR-LOCAL | 全部核心功能本地运行，不依赖云端平台。 |
| NFR-OFFLINE | 核心功能（镜像、解析、全文检索、规则、静态校验、CLI、Skill、MCP）无网络可用。 |
| NFR-CROSS-PLATFORM | Windows、Linux、macOS 三平台通过验收（含安装、更新、回滚、卸载）。 |
| NFR-MODEL-OPTIONAL | Embedding / Reranker / 提取 / 语义审查 Provider 全部可插拔；默认推荐 bge-m3 与 bge-reranker-v2-m3。 |
| NFR-TRACE | 所有规范、Skill、校验结果必须具备可追溯性。 |
| NFR-SECURITY | 不自动执行不可信脚本；MCP 默认只读；改造必须人工批准。 |
| NFR-LICENSE | Apache 2.0；外部实验仓库单独记录许可证，未确认不得打包。 |
| NFR-PERF | SQLite 为事实来源；LanceDB 为可重建派生索引；检索支持精确规则号与中文语义。 |
| NFR-COMPAT | 每个适配器至少完成一项真实审查任务；MCP 工具可调用。 |
| NFR-DETERMINISM | 同一快照重复编译、重复静态校验结果一致。 |

## 6. 最终完成标准（来自方案第 19 节）

产品只有同时满足以下 21 项才算完成：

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

## 7. 需求优先级与阶段映射

S0 只固化契约与设计。功能需求按阶段拆分实施，但全部直接进入最终产品：

| 阶段 | 覆盖需求 |
| --- | --- |
| S1 | 配置、存储、事件、日志、Provider 接口（FR-RUNTIME 基础） |
| S2 | FR-SRC-01…07 |
| S3 | FR-BOOK-01…04 |
| S4 | FR-KNOW-01…04、FR-EVID-01…03 |
| S5 | FR-EXP-01…04 |
| S6 | FR-STD-01…05、FR-PROFILE-01…03 |
| S7 | 混合检索与检索评估 |
| S8 | FR-GOV-01、02（静态部分） |
| S9 | FR-GOV-01（动态/语义部分） |
| S10 | FR-SKILL-01…03 |
| S11 | FR-ADAPTER-01…03、FR-MCP-01…02 |
| S12 | FR-GOV-03、04 |
| S13 | FR-RUNTIME-01…04、NFR 全部 |

## 8. 约束

* 本产品不开发 MVP；阶段拆分仅用于实施、测试与人工验收；
* 任何需求缩减、跳过或重定义必须经过用户明确同意并以 ADR 记录；
* 文档冲突按权威文档优先级处理（见 AGENTS.md）。
