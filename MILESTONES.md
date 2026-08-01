# AES Lab 开发里程碑（MILESTONES）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 15 节  
机器校验：`uv run aes-dev validate-milestones`

阶段拆分仅用于实施、测试和人工验收。每个阶段代码都必须直接进入最终产品，
不允许创建后续需要整体推翻的临时实现，不允许降低最终产品定义。

## S0 产品契约与最终设计

### 交付

* 产品需求、系统架构、领域模型、安全模型、存储模型、更新模型、兼容性矩阵；
* Book Kernel 设计、证据模型、实验模型、规范模型、Skills 架构、适配器架构；
* 全部公共 Schema（21 个）与正/反示例；
* ADR 目录与已接受 ADR；
* 阶段验收标准；
* Monorepo 骨架；
* `aes-dev` 开发工具（validate-schemas / validate-doc-links / validate-architecture / validate-milestones / validate-traceability-model）；
* 契约测试（tests/contract）；
* S0-PLAN / S0-RESULT / S0-REVIEW；
* Git Commit `feat(s0): freeze final architecture and contracts` 与 Tag `aes-s0-accepted`。

### 验收标准

```bash
uv sync
uv run pytest tests/contract
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

全部命令退出码为 0，且：

1. 全部 Schema 可以加载；
2. 正确示例通过；
3. 错误示例被拒绝；
4. 模块依赖方向无循环；
5. Book Kernel 是核心架构组成；
6. `ai-agent-book` 的处理链路被完整设计；
7. 所有后续阶段有明确验收条件；
8. 没有将产品降级为 MVP；
9. 独立审查没有阻断问题；
10. 所有验收命令退出码为 0。

### 约束

本阶段直接实现最终架构契约，不缩减为 MVP，不简化 Schema，不推迟追溯模型。

## S1 核心运行时和本地存储

### 交付

* 配置系统（分层：默认/用户/项目/环境变量）；
* 插件系统；
* SQLite（事实来源）与 FTS5 基础；
* Alembic 迁移；
* 文件事务；
* 备份恢复；
* 事件总线；
* 日志；
* 错误模型（REVIEW_REQUIRED 与确定性失败分离）；
* Provider 接口（Embedding/Reranker/Extraction/SemanticReview）。

### 验收标准

* 配置层级正确、不静默覆盖用户配置；
* 事务回滚正确；
* 路径安全（越界访问被拒绝）；
* Windows、Linux、macOS 路径语义一致；
* 数据库迁移可执行、可回滚；
* 单元/集成/安全测试全部通过；
* 独立审查无阻断问题；
* 验收命令退出码为 0。

### 约束

本阶段直接实现最终运行时内核，不缩减为 MVP，不跳过迁移与回滚能力。

## S2 ai-agent-book 镜像和来源治理

### 交付

* Git Source Adapter；
* Commit 固定；
* 不可变 Snapshot；
* License Manifest；
* Source Diff；
* 外部仓库登记；
* 增量同步。

### 验收标准

* 固定 Fixture 仓库同步；
* 重复同步幂等（同一 Commit 不产生新快照）；
* Commit 变更产生新快照；
* 不覆盖旧快照；
* 未知许可证不打包；
* 实验数量动态发现；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终来源治理能力，不缩减为 MVP，不自动克隆外部仓库。

## S3 Book Compiler

### 交付

* Markdown AST 编译；
* Stable Block ID（`AAB:<commit>:<file>:<heading-hash>:<ordinal>`）；
* 章节、表格、代码、引用、图片解析；
* Experiment Link Parser；
* Source Block 数据库。

### 验收标准

* 同一 Commit 重复编译结果一致；
* 标题移动产生可解释 Diff；
* 代码块不被破坏；
* 所有 Block 可追溯至文件和位置；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终 Book Compiler，不缩减为 MVP，不使用固定 Token 粗切分。

## S4 Knowledge Atomizer 和 Evidence Graph

### 交付

* 13 类知识原子；
* 确定性提取；
* 模型辅助提取（Provider/Prompt 记录）；
* Review Queue；
* Evidence Graph（SQLite 节点/边表）；
* Trace API。

### 验收标准

* 所有接受知识均有来源；
* 模型生成内容标记 Provider 和 Prompt；
* 被拒绝知识不进入正式索引；
* 任意知识可追溯原文；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终知识内核，不缩减为 MVP，模型内容不直接进入正式规范。

## S5 Experiment Registry 和 Harness

### 交付

* 自动实验发现；
* Manifest；
* 状态导入（upstream_status 与 aes_status 分离）；
* 外部依赖登记；
* 安全 Runner；
* Evidence Artifact；
* 实验报告。

### 验收标准

* 实验数量动态发现；
* 目录存在不等于通过；
* Runner 不执行未批准脚本；
* 失败和部分完成被正确表示；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终实验体系，不缩减为 MVP，不以依赖安装成功冒充实验通过。

## S6 Standards Compiler 和规范治理

### 交付

* Candidate Rule；
* Evidence Level（E0–E4）；
* 规则审核；
* 晋升；
* Profile（10+，可组合）；
* 豁免（有期限与理由）；
* 版本；
* 规则迁移。

### 验收标准

* 上游知识变化不自动修改稳定规范；
* E0 不得成为稳定 MUST；
* Profile 合并可预测；
* 豁免有期限和理由；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终规范体系，不缩减为 MVP，不自动把书中观点升级为强制规范。

## S7 混合检索和检索评估

### 交付

* SQLite FTS5；
* LanceDB；
* Embedding Provider；
* RRF；
* Reranker；
* Citation；
* Retrieval Dataset。

### 验收标准

* 精确规则号检索；
* 中文语义检索；
* 章节完整获取；
* 引用正确率；
* Recall@K、MRR、nDCG 指标可复现；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终混合检索，不缩减为 MVP，LanceDB 只作可重建派生索引。

## S8 Project Inspector 和静态 Validator

### 交付

* Detector 插件；
* Project Inventory；
* Profile 推荐；
* Static Check；
* Evidence（文件与行号）；
* Terminal、JSON、Markdown、HTML、SARIF 报告；
* CI 退出码。

### 验收标准

* 多类 Fixture 项目；
* 文件和行号证据；
* 置信度；
* REVIEW_REQUIRED 语义；
* CI 退出码正确；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终静态校验能力，不缩减为 MVP，无法确定的问题不得伪装成确定性失败。

## S9 Runtime Evaluation 和 Semantic Review

### 交付

* 隔离 Runner；
* Evaluation Dataset；
* Tool、RAG、多轮、安全、性能评估；
* Semantic Reviewer Provider；
* 成本记录。

### 验收标准

* 不启动未经批准项目；
* 可重置环境；
* 重复执行；
* 模型不可用时正确降级；
* 语义意见不伪装成确定性失败；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终评估体系，不缩减为 MVP，不以 Mock 结果证明端到端完成。

## S10 Workflow 和 Skill Compiler

### 交付

* Workflow Definition；
* 16 个通用 Skills；
* Tool Adapter Compiler；
* Skill Validation；
* Skill Trigger Evals；
* Skill Result Evals。

### 验收标准

* Skill 可被正确发现；
* 不相关任务不误触发；
* 使用 Skill 后结果优于基线；
* Skill 不复制整套规范；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终 Skills 体系，不缩减为 MVP，Skill 不保存完整书籍正文。

## S11 MCP 和开发工具 Adapter

### 交付

* MCP STDIO；
* 本地 Streamable HTTP；
* Claude Code / Codex / Copilot / Cursor / Gemini CLI / Generic Adapter。

### 验收标准

* 自动检测；
* 安装幂等；
* 配置备份；
* 卸载恢复；
* MCP 工具可调用；
* 各工具至少完成一项真实审查任务；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终集成层，不缩减为 MVP，缺少 Hooks 不得拒绝接入。

## S12 项目创建、审查和改造

### 交付

* `aes new`；
* `aes audit`；
* Migration Plan；
* Worktree Apply；
* Release Gate；
* 前后对比。

### 验收标准

* 新项目符合选定 Profile；
* 旧项目先建立基线；
* 改造失败可回滚；
* 业务测试不退化；
* 报告可追溯到书籍知识；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终改造能力，不缩减为 MVP，不允许一次性改造全部问题。

## S13 安装、更新、Web UI 和正式发布

### 交付

* pipx 安装；
* Windows / macOS / Linux 安装脚本；
* 离线 Bundle；
* Updater；
* Project Lock；
* Web UI（React + TypeScript + Vite，仅 127.0.0.1）；
* 发布文档；
* 正式 Release。

### 验收标准

* 全新机器安装；
* 离线安装；
* 更新；
* 回滚；
* 卸载；
* 三平台测试；
* 真实项目端到端测试；
* `ai-agent-book` 新快照升级演练；
* 测试全部通过；独立审查无阻断问题；验收命令退出码为 0。

### 约束

本阶段直接实现最终发布能力，不缩减为 MVP，核心功能不依赖云端平台。
