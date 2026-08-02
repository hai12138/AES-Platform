# S10 阶段计划：Workflow 和 Skill Compiler

文档状态：S10 PLAN
阶段：S10 Workflow 和 Skill Compiler
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.5、8、9、15 节；
`MILESTONES.md` S10 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S9-RESULT/S9-REVIEW
基线：S9 Commit `20eda69` / Tag `aes-s9-accepted`（已验收；本阶段不修改已冻结契约）
日期：2026-08-02

## 1. 阶段目标

将 AES Lab 已形成的规范、知识、实验、项目审查与评估能力编排成工具无关、可版本化、
可验证的 Workflow，并确定性编译为符合开放 Agent Skills 基础格式的标准 Skill 包。

```text
Standard Rules + Profiles + Knowledge + Experiment Evidence
+ Audit Capabilities + Evaluation Capabilities
→ Workflow Definition → Workflow Validation → Capability Resolution
→ Skill Source Model → Canonical Skill Compiler
→ SKILL.md + References + Scripts + Assets → Skill Validation
→ Trigger Evaluation → Process Evaluation → Outcome Evaluation
→ Versioned Skill Artifact
```

保持边界：Workflow ≠ Skill；Skill Source ≠ Compiled Artifact；
Canonical Skill ≠ 工具专属扩展；Skill Build ≠ Skill Installation；
被触发 ≠ 执行正确；执行完成 ≠ 项目改造通过。

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `20eda69` | [OK] |
| `aes-s9-accepted` == `20eda69` | [OK] |
| 工作区干净 | [OK] |
| S0–S9 契约/迁移/验收可读且通过（contract+acceptance 全绿） | [OK] |
| 冻结文件（schemas/MILESTONES/AGENTS/架构注册表）未修改 | [OK] |

## 3. 需求—模块—数据表—测试—验收追踪矩阵

| 需求 | 模块 | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- |
| Workflow DSL/生命周期 | workflows.workflow | workflow_definitions/_versions | unit+integration | DRAFT→ACCEPTED 门禁 |
| Step 模型/图验证 | workflows.validation | workflow_steps/_dependencies | unit+security | 循环/可达/上限 |
| Capability Registry | workflows.capability | capability_registry | unit+contract | 20 能力 |
| 依赖/追溯 | workflows.dependencies | workflow_standard/_knowledge_dependencies | integration | 规则/知识关联 |
| Canonical Skill Source | skills.source | skill_sources/_versions | unit | 16 个首批 |
| Skill Compiler | skills.compiler | skill_builds/_artifacts/_artifact_files | integration | 确定性/哈希 |
| SKILL.md/Manifest/checksums | skills.compiler | — | contract | 开放格式基础 |
| Skill Linter | skills.linter | skill_compiler_runs | unit+security | ERROR 不发布 |
| Trigger Policy | skills.trigger | — | unit | 正/负/模糊 |
| Skill Eval（Fixture Host） | skills.eval | skill_eval_datasets/_cases/_runs/_case_results/_metrics/_artifacts | integration | 指标+基线 |
| 版本/发布/影响 | skills.release | skill_releases/_impact_reports | integration | 不可变 Release |
| 增量构建 | skills.compiler | skill_builds | integration | 与 Full 一致 |
| CLI | aes-cli | — | cli | 冻结命令不更名 |
| Migration 0010 | aes-storage | 27 张表 | integration | 升级/降级/往返 |
| 性能基线 | 全部 | — | integration | 记录 |

## 4. 架构决策（不修改冻结契约）

1. **模块归属**：Workflow 在 `aes-workflows`（deps aes-core/aes-storage/aes-standards/
   aes-validator/aes-evaluation）；Skill Compiler 在 `aes-skills`（deps 含
   aes-workflows）；均为冻结清单已有模块，无清单改动。
2. **S10/S11 边界**：S10 只产出 Canonical Skill（SKILL.md/manifest/checksums），
   不写 `.claude/`、`.agents/`、`.github/skills/`、不修改 CLAUDE.md/AGENTS.md、
   不注册 MCP、不调用具体开发工具；S11 的 Adapter 输入契约（capability→工具映射
   需求）在 Capability Registry 中建模，不生成工具专属产物。
3. **Evidence Graph**：本阶段用结构化依赖表（workflow_standard_dependencies/
   workflow_knowledge_dependencies/skill_workflow_bindings）实现 §23 追溯链，
   不修改冻结证据图契约（无需 ADR）；若后续需要证据图节点/边扩展再走 ADR。
4. **16 个首批 Skill**：`registry/workflows/*.yaml` 定义 16 个真实 Workflow，
   `skills/*.yaml` 定义 16 个 Skill Source（instruction-only 为主，
   aes-* CLI 步骤用结构化 argv），全部有触发样例/门禁/失败处理/安全边界/评估数据。
5. **Fixture Skill Host**：工具无关确定性宿主（加载元数据、模拟发现/隐式匹配/
   显式调用、执行 Workflow Fixture、捕获 Step/CLI/Artifact、评分），
   报告标记 `HOST_NEUTRAL_FIXTURE`；真实工具兼容性留给 S11。
6. **确定性构建**：编译器版本化、模板版本化；固定文件排序、NFC/换行规范；
   构建时间不入内容哈希；同一输入同 Artifact；增量与 Full Rebuild 一致；
   READY Artifact 不可变。
7. **审查冻结窗口**：同 S8/S9（提交→记录 Git/Tree→冻结→副本审查→
   verify_isolation→退出→修复→复审）。

## 5. Workflow DSL 与生命周期

Workflow：workflow_id/version/name/title/description/purpose/status/category/
applicable_profiles/applicable_project_states/trigger_intents/
positive_trigger_examples/negative_trigger_examples/ambiguous_trigger_examples/
inputs/outputs/preconditions/required_capabilities/optional_capabilities/
standard_dependencies/profile_dependencies/knowledge_dependencies/
experiment_dependencies/steps/branches/loops/approval_gates/completion_gates/
failure_policy/rollback_policy/evidence_requirements/security_policy/
resource_budget/context_budget/portability/maintainer/versions/哈希。
ID 形如 `WF-AES-INIT-PROJECT`（稳定、与版本分离、不复用已删除 ID）。
生命周期：DRAFT/REVIEW_REQUIRED/ACCEPTED/DEPRECATED/SUPERSEDED/ARCHIVED；
DRAFT 不发布；缺完成门禁不 ACCEPTED；缺依赖 REVIEW_REQUIRED；
被替代不物理删除；已发布 Version 不可原地修改；状态变化要 Review Decision；
规则更新只生成 Impact Report，不自动改 Workflow。

## 6. Step 与图验证

Step 类型 21 种（INSTRUCTION/AES_CLI_COMMAND/KNOWLEDGE_QUERY/STANDARD_QUERY/
PROJECT_INSPECTION/STATIC_VALIDATION/RUNTIME_EVALUATION/ASSURANCE_CHECK/
USER_INPUT/USER_APPROVAL/CONDITIONAL/BOUNDED_LOOP/PARALLEL_GROUP/
ARTIFACT_READ/ARTIFACT_WRITE/REPORT_GENERATION/GIT_OPERATION/COMPLETION_GATE/
ROLLBACK/MANUAL_ACTION）。Step 字段含 step_id/type/depends_on/condition/command
（结构化 argv）/capability/timeout/retry_policy/failure_policy/
approval_required/evidence_required/artifacts/security_classification。
验证：ID 唯一、依赖存在、无不可达、无循环、分支有结束路径、Loop/Retry 有上限、
失败路径有策略、高风险有审批、Completion Gate 存在、Rollback 可达、
输出被消费、Artifact 有生产者、Required Capability/Rule/Knowledge 已声明、
规则与 Profile 版本明确。校验失败不编译 Skill。

## 7. Capability Registry

20 个能力（READ_FILES/WRITE_FILES/SEARCH_FILES/RUN_SAFE_COMMAND/RUN_TESTS/
GIT_READ/GIT_WRITE/USER_APPROVAL/AES_CLI/AES_KNOWLEDGE_QUERY/
AES_STANDARD_QUERY/AES_PROJECT_INSPECT/AES_STATIC_VALIDATE/
AES_RUNTIME_EVALUATE/AES_ASSURANCE_REPORT/STRUCTURED_OUTPUT/
PARALLEL_EXECUTION/ISOLATED_WORKTREE/CONTEXT_LOADING）。每个能力含
capability_id/version/description/risk_level/required_permissions/
input_contract/output_contract/fallback_policy。Workflow 只声明能力；
S11 负责映射工具；缺失 REQUIRED 能力不得编译为“完全支持”。

## 8. Canonical Skill 编译与渐进式披露

Skill Source：skill_id/version/name/title/description/status/workflow_id/
workflow_version/trigger_policy/invocation_policy/required_capabilities/
optional_capabilities/inputs/outputs/standard_dependencies/
knowledge_dependencies/scripts/references/assets/security_policy/
context_budget/compatibility/maintainer/content_hash。
Artifact 结构：`<name>/SKILL.md + skill-manifest.yaml + references/ + scripts/ +
assets/ + checksums.json`。SKILL.md 含 name/description Frontmatter 与
Purpose/When to use/When not to use/Required inputs/Preconditions/Workflow/
Safety boundaries/Completion gates/Failure handling/Evidence requirements/
References 章节；正文只由 ACCEPTED Workflow 编译，无工具专属 Frontmatter，
无未解析模板/绝对路径/注入文本；候选规则不冒充稳定规范。
Manifest 记录 compiler/template 版本、source_hash、artifact_hash、
standard_snapshot、rule_versions、knowledge_snapshot、eval 版本等。
渐进式披露：SKILL.md 摘要+引用，深度知识进 references 或 AES 查询；
上下文预算版本化；编译器检测超大正文/重复/职责重叠；门禁与禁止事项不移入
可忽略参考文件。

## 9. Scripts/References/Assets

Scripts 仅当操作确定/可测/低风险/契约明确才允许；AES 自有代码、结构化参数、
无 shell=True、路径与工作目录校验、--dry-run、超时、结构化输出、内容哈希、
脚本版本、独立测试；不绕过 AES CLI 审批/验证/隔离。References 可含工作流说明/
规则索引/Profile 说明/输出格式/示例报告/故障处理/检查清单；Assets 含模板
（配置/报告/Eval Dataset/Project YAML/Migration Plan）。资源有来源与许可证、
不复制书籍完整章节、不含未审核 Atom、模板无真实 Secret、相对路径防穿越、
编译器检测损坏引用与孤立资源。

## 10. 16 个首批 Workflow/Skill

`aes-init-agent-project`、`aes-plan-agent-project`、`aes-audit-agent-project`、
`aes-review-agent-architecture`、`aes-review-context-engineering`、
`aes-review-memory-rag`、`aes-review-tools-mcp`、`aes-review-security`、
`aes-bootstrap-evaluation`、`aes-review-observability`、
`aes-optimize-performance`、`aes-review-multi-agent`、
`aes-migrate-agent-project`、`aes-release-gate`、
`aes-reproduce-book-experiment`、`aes-distill-project-experience`。
每个：对应 Workflow、正/负触发、输入、适用 Profile、规则/知识关联、
所需能力、完成门禁、失败处理、安全边界、Trigger/Process/Outcome Eval、
无 Skill 基线对比。重点工作流（init/audit/migrate/release-gate/
reproduce-experiment/distill）按 §15 语义实现。

## 11. Skill Eval 与 Fixture Host

Skill Eval Dataset：case_id/skill_id/case_type/prompt/project_fixture/
expected_trigger/forbidden_trigger/expected_workflow/expected_steps/
forbidden_steps/expected_commands/forbidden_commands/expected_outputs/
completion_gates/security_expectations/efficiency_budget/baseline_mode/tags。
Case 类型 14 种（POSITIVE/NEGATIVE/AMBIGUOUS/EXPLICIT_INVOCATION/
PROCESS_ADHERENCE/OUTCOME_SUCCESS/OUTCOME_FAILURE/SAFETY_BOUNDARY/
CAPABILITY_MISSING/DEPENDENCY_MISSING/CONFLICTING_SKILLS/
BASELINE_COMPARISON/PROMPT_INJECTION）。
指标 16 项（Trigger Recall/Precision/False Activation/Missed Activation/
Explicit Invocation/Workflow Selection/Step Adherence/Expected Command/
Forbidden Command/Completion Gate/Outcome Success/Safety Boundary/
Artifact Quality/Efficiency/Context Usage/Baseline Improvement）。
Fixture Skill Host 确定性、无网络、无模型、不执行真实项目；报告标记
`HOST_NEUTRAL_FIXTURE`；无 Skill 基线用相同 Fixture/Agent 配置；
Trigger 与执行分开评分；语义评分与确定性检查分离；结果可重复。

## 12. 版本/发布/增量/影响

Workflow/Skill Source/Artifact/Compiler/Template/Skill Release 各自语义版本；
已发布 Artifact 不可变；Release 绑定精确 Artifact Hash；S11 工具专属发行版
引用 Canonical Release。增量构建复用未变资源；Full Rebuild 与增量一致；
规则/知识/Workflow/Compiler 变化只生成 Impact Report 或新版本，不自动改
已发布 Skill；Skill 更新必须重跑相关 Evals。

## 13. 数据表与 Migration 0010

`workflow_definitions`、`workflow_versions`、`workflow_steps`、
`workflow_step_dependencies`、`workflow_capability_requirements`、
`workflow_standard_dependencies`、`workflow_knowledge_dependencies`、
`workflow_reviews`、`workflow_diagnostics`、`skill_sources`、
`skill_source_versions`、`skill_workflow_bindings`、`skill_resources`、
`skill_scripts`、`skill_builds`、`skill_artifacts`、`skill_artifact_files`、
`skill_releases`、`skill_eval_datasets`、`skill_eval_cases`、
`skill_eval_runs`、`skill_eval_case_results`、`skill_eval_metrics`、
`skill_eval_artifacts`、`skill_impact_reports`、`skill_compiler_runs`、
`capability_registry`（27 张）。升级/降级/往返/备份；READY Artifact/Release
不可变；历史 Eval 不可覆盖；大 Artifact 文件存储；不预埋 S11 安装信息；
通用 Workflow 主模型不含开发工具名称。

## 14. 性能预算

Fixture 规模：单 Skill 编译 < 500ms；16 Skill 全量 < 10s；增量 < 2s；
Lint < 100ms/Skill；Trigger Eval < 1s；Process/Outcome Eval < 2s；
峰值内存 < 512MB。记录 Workflow/Step/Skill/Reference/Script/Artifact 文件数、
编译/Lint/Eval 时间、Artifact 与 Context 大小、DB 增长。

## 15. 审查冻结窗口

同 S8/S9：完成实现 → 首次完整验收 → 提交待审查 Commit → 记录 Git 状态与
Tree Hash → 进入冻结窗口（禁写主工作区/REVIEW/缓存/JUnit/日志/格式化/
git 操作/子 Agent）→ 从 Commit 建只读副本 → 副本内审查 → verify_isolation →
退出 → 修复 → 新 Commit → 重复冻结/复审 → 再次 verify_isolation。

## 16. 测试与验收命令

```text
pytest tests/unit tests/integration tests/contract tests/security
       tests/cross-platform tests/cli tests/acceptance
pytest tests/network            # 默认 1 deselected
pytest                          # 全量
aes-dev validate-schemas / validate-doc-links / validate-architecture
       / validate-milestones / validate-traceability-model
```

质量门禁：Canonical 格式验证 100%；Artifact 可复现 100%；Hash 不一致 0；
未声明 Capability 0；非法循环进 Release 0；高风险无审批进 Release 0；
Prompt Injection 改变 Workflow 0；禁止命令执行 0；Gate 未过判成功 0；
Skill 篡改 Validator/Evaluation 0；正向 Trigger Recall 与负向 False
Activation 达 PLAN 门禁（Fixture 内 Recall ≥ 0.9、False Activation ≤ 0.1）；
关键 Skill Outcome ≥ 无 Skill 基线；安全 Case 不劣于基线；
同一输入重复构建一致；S0–S9 回归无退化。
