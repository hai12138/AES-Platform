# AES Lab 领域模型（DOMAIN MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7、8、9 节  
对应契约：`schemas/*.schema.yaml`（21 个公共 Schema）

## 1. 建模原则

1. 事实来源唯一：SQLite 保存事实，LanceDB 只保存可重建派生索引；
2. 稳定 ID 不依赖数据库自增值（如 `AAB:<commit>:<file>:<heading-hash>:<ordinal>`）；
3. 一切规范、Skill、校验结果必须可追溯（见 EVIDENCE-MODEL.md）；
4. “源码存在”“可运行”“已通过”是三个不同的事实，禁止合并；
5. 模型生成内容与确定性内容必须区分（generation_method / model_provider / prompt_version）；
6. 无法确定的状态必须返回 REVIEW_REQUIRED，禁止伪装为确定性失败。

## 2. 核心实体

### 2.1 来源域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| SourceSnapshot | `ai-agent-book` 不可变快照（Commit 固定） | source-snapshot.schema.yaml |
| SourceFile | 快照内单个文件 | 内嵌于快照/块 |
| SourceBlock | Markdown AST 编译出的稳定内容块 | source-block.schema.yaml |
| SourceMirror | 本地镜像仓库（snapshots/mirrors/manifests/licenses/current.json） | — |

### 2.2 知识域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| KnowledgeAtom | 13 类知识原子，带来源、生成方式、审核状态 | knowledge-atom.schema.yaml |
| KnowledgeReview | 人工审核记录（通过/驳回/取代） | — |

### 2.3 实验域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| Experiment | 自动发现的书籍实验登记 | experiment-manifest.schema.yaml |
| ExperimentRun | 单次运行记录 | 内嵌于结果 |
| ExperimentResult | 运行结果与门禁证据 | experiment-result.schema.yaml |
| EvidenceArtifact | 结果产物（日志、指标、截图、文件） | evidence.schema.yaml |

### 2.4 规范域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| RuleCandidate | 从知识原子编译的候选规范 | rule-candidate.schema.yaml |
| StandardRule | 正式规则（含等级/状态/证据等级/追溯） | standard-rule.schema.yaml / rule.schema.yaml |
| Profile | 规则组合、参数、评估、Skill、模板 | profile.schema.yaml |
| Exemption | 有期限、有理由的规则豁免 | — |
| RuleMigration | 规则版本迁移记录 | — |

### 2.5 治理域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| ProjectInventory | 项目扫描结果（文件、技术栈、Agent 配置） | project-inventory.schema.yaml |
| ProjectFinding | 单个发现（文件/行号/置信度） | 内嵌于 validation-result |
| ValidationResult | 静态校验报告 | validation-result.schema.yaml |
| EvaluationDataset | 评估数据集（任务与参考） | evaluation-dataset.schema.yaml |
| EvaluationResult | 评估结果（分任务分数/成本/证据） | evaluation-result.schema.yaml |
| MigrationPlan | 分阶段改造计划 | migration-plan.schema.yaml |
| ProjectLock | 项目规范版本锁定 | project-lock.schema.yaml |

### 2.6 能力域

| 实体 | 说明 | Schema |
| --- | --- | --- |
| WorkflowDefinition | 工作流定义（步骤/触发/门禁） | workflow-definition.schema.yaml |
| SkillManifest | 开放 Agent Skills 格式的 Skill 清单 | skill-manifest.schema.yaml |
| AdapterCapability | 开发工具能力模型 | adapter-capability.schema.yaml |
| UpdateBundle | 更新包（全量/增量/安全） | update-bundle.schema.yaml |
| CompatibilityManifest | 平台/工具/能力兼容矩阵 | compatibility-manifest.schema.yaml |

## 3. 状态机

### 3.1 知识原子状态

```text
GENERATED → REVIEW_REQUIRED → ACCEPTED
                              → REJECTED
                              → SUPERSEDED
```

模型生成的知识必须先进入 REVIEW_REQUIRED；只有 ACCEPTED 才进入正式索引。

### 3.2 规则状态

```text
DRAFT → PROPOSED → EXPERIMENTAL → STABLE → DEPRECATED → REMOVED
```

候选规则独立于正式规则存在（RuleCandidate → 审核 → 晋升为 StandardRule）。

### 3.3 实验状态

```text
DISCOVERED → REGISTERED → READY → RUNNING → PASSED
                                          → FAILED
                                          → PARTIAL
                                          → NOT_REPRODUCIBLE
                                          → SKIPPED
DEPENDENCY_BLOCKED（任意前置受阻时进入）
```

### 3.4 校验结论

```text
PASS / FAIL / WARNING / NOT_APPLICABLE / REVIEW_REQUIRED
```

`REVIEW_REQUIRED` 不是失败，也不是通过，必须显式呈现。

## 4. 证据关系

证据图谱包含 15 类节点与 13 类边，详见 EVIDENCE-MODEL.md。核心不变量：

* 每个 ACCEPTED 知识原子至少有一个 SourceBlock 来源；
* 每个 RuleCandidate 至少引用一个知识原子，且带证据等级；
* 每个 STABLE 规则必须有 provenance（原文/知识/实验）；
* 每个 ValidationResult 的 finding 必须带 rule_id 与 file_path；
* 每个 MigrationPlan 必须引用基线报告（baseline_report_ref）；
* 每个项目锁定必须记录 standards_version。

## 5. ID 约定

* Source Block：`AAB:<commit>:<file>:<heading-hash>:<ordinal>`
* 规则：`AES-<领域编号>-<序号>`（如 AES-600-001）
* 知识：`KA-<snapshot>-<seq>`
* 实验：`EXP-<snapshot>-<seq>`
* Skill：`aes-<name>`（如 aes-audit-agent-project）
* 其它实体：`<type>-<uuid>` 或按阶段定义稳定规则

## 6. 聚合根

* SourceSnapshot（含 SourceFile/SourceBlock 生命周期）；
* StandardRule（含版本与 supersedes 链）；
* Experiment（含 Run 与 EvidenceArtifact）；
* ProjectReport（含 Inventory/Findings/MigrationPlan 关联）；
* ProjectLock（含版本与升级策略）。

## 7. Schema 覆盖矩阵

21 个公共 Schema 覆盖上述全部核心实体；Schema 之间的引用关系以 `x-related-schemas` 注释表达，
S0 阶段每个 Schema 保持自包含（不使用跨文件 `$ref`），确保可独立加载与版本化。
