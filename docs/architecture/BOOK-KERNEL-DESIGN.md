# AES Lab Book Kernel 设计（BOOK KERNEL DESIGN）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7 节  
核心原则：`ai-agent-book` 是产品内核，不是普通知识源。

## 1. 定位

Book Kernel 由 `aes-book`、`aes-knowledge`、`aes-experiments` 三个模块构成，
是产品处理链的起点与事实来源入口：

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

Book Kernel 负责该链路前两跳（Book → Knowledge）以及实验登记，并支撑 Evidence Kernel。

## 2. Source Mirror（来源镜像）

### 2.1 目录布局

```text
~/.aes/sources/ai-agent-book/
├── snapshots/<commit-sha>/
├── mirrors/
├── manifests/
├── licenses/
└── current.json
```

### 2.2 快照清单（Source Snapshot Manifest）

```yaml
source_id: ai-agent-book
repository: <url>
branch: <branch>
commit_sha: <sha>
sync_time: <iso8601>
canonical_language: zh-CN
canonical_path: book/
license: <license>
file_count: <int>
chapter_count: <int>
experiment_count: <int>   # 动态发现，禁止硬编码为 95
external_repository_count: <int>
content_hash: <hash>
parser_version: <semver>
```

### 2.3 镜像规则（来自基线 7.1）

1. 中文 `book/` 是默认权威正文；
2. 翻译版本默认不进入主索引，可作为可选语言索引；
3. 实验数量必须动态发现，不能硬编码；
4. `EXPERIMENT_STATUS.md` 必须单独解析；
5. “源码存在”和“实验完成”必须是两个字段；
6. 外部仓库默认只登记，不自动克隆；
7. 克隆外部仓库前检查许可证；
8. 所有来源固定 Commit；
9. 上游更新不能直接覆盖当前知识快照；
10. 快照不可变：同一 commit_sha 的重复同步必须幂等且不产生新快照。

## 3. Book Compiler（aes-book）

### 3.1 编译方式

使用 Markdown AST（如 markdown-it / mdast 等价物），禁止固定 Token 粗切分。

### 3.2 解析元素

章节、标题层级、段落、列表、表格、代码块、引用、链接、图片引用、SVG 文件、
公式、脚注、实验描述、外部仓库映射。

### 3.3 Source Block 契约

```yaml
source_block_id: AAB:<commit>:<file>:<heading-hash>:<ordinal>
source_id: ai-agent-book
snapshot_id: <commit-sha>
file_path: book/xx/yy.md
heading_path: [<h1>, <h2>, ...]
block_type: PARAGRAPH | LIST | TABLE | CODE_BLOCK | QUOTE | ...
ordinal: <int>
raw_content: <原文>
normalized_content: <规范化文本>
content_hash: <sha256>
previous_block_id: <id | null>
next_block_id: <id | null>
parent_block_id: <id | null>
source_location: <file>:<line-start>-<line-end>
```

稳定 ID 特性：

* 不依赖数据库自增值；
* 同一 Commit 重复编译结果一致（内容哈希确定）；
* 标题移动产生可解释 Diff（heading-path 变化而 content_hash 不变）；
* 代码块原样保留，不被分词破坏。

### 3.4 实验链接解析

Book Compiler 识别实验描述与外部仓库映射，输出指向 Experiment Registry 的链接，
供 S5 自动发现使用。解析不评判实验状态，只登记位置与元数据。

## 4. Knowledge Atomizer（aes-knowledge）

### 4.1 知识原子类型（13 类）

```text
Concept
Principle
Pattern
AntiPattern
DecisionGuide
Procedure
Checklist
Metric
Constraint
FailureMode
ExperimentClaim
EvidenceClaim
OpenQuestion
```

### 4.2 知识原子字段

```yaml
knowledge_id:
type: <13 类之一>
title:
statement:
description:
applies_to:
preconditions:
recommended_actions:
prohibited_actions:
limitations:
exceptions:
source_blocks: [<source_block_id>, ...]   # 至少 1 个
generation_method: DETERMINISTIC | MODEL_ASSISTED | MANUAL
model_provider: <provider | null>
model_version: <version | null>
prompt_version: <version | null>          # MODEL_ASSISTED 时必填
review_status: GENERATED | REVIEW_REQUIRED | ACCEPTED | REJECTED | SUPERSEDED
confidence: <0..1>
content_hash:
```

### 4.3 提取方式

* 确定性提取：基于 AST 结构与模板，可复现、无模型依赖；
* 模型辅助提取：调用 ExtractionModelProvider，必须记录 provider/model_version/prompt_version；
* 人工维护：直接录入，标记 MANUAL。

模型生成内容不得直接进入正式规范；必须先进入 REVIEW_REQUIRED。

### 4.4 知识状态与索引

只有 ACCEPTED 知识进入正式索引（FTS5 + 向量索引）。REJECTED 知识保留审计记录但不进入索引；
SUPERSEDED 知识保留追溯但不再作为推荐依据。

## 5. Experiment Registry（aes-experiments）

Book Kernel 负责实验发现与登记（详见 EXPERIMENT-MODEL.md）：

* 自动发现全部实验（动态计数）；
* 解析 `EXPERIMENT_STATUS.md`；
* 登记外部仓库与许可证；
* 状态导入（upstream_status 与 aes_status 分离）。

## 6. 上游更新流程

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

自动允许：新建原始快照、更新全文与向量索引、生成候选知识差异、生成影响报告。

自动禁止：修改稳定规范、修改 MUST 等级、修改 Skill 正式工作流、修改 Validator 发布门禁、
改变已有项目锁定版本。

## 7. Book Kernel 验收要点

* 同一 Commit 重复编译结果一致；
* 标题移动产生可解释 Diff；
* 代码块不被破坏；
* 所有 Block 可追溯至文件与位置；
* 所有接受知识均有来源；
* 模型生成内容标记 Provider 与 Prompt；
* 被拒绝知识不进入正式索引；
* 任意知识可追溯原文；
* 实验数量动态发现；“目录存在”不等于“实验通过”。

## 8. 与最终产品的关系

Book Kernel 不是一次性导入工具，而是持续运行的编译内核：

* 每次上游更新触发知识差异与影响分析；
* 稳定规范与 MUST 等级不被上游自动修改；
* 项目锁定版本不受上游漂移影响；
* 所有下游产物（规则、Skill、校验器、改造建议）均可追溯回书籍原文与实验。
