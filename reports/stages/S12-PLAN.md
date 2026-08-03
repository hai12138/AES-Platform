# S12 Plan — 项目创建、审查和迁移闭环

- Stage: S12
- Baseline: HEAD `9d9588e` / Tag `aes-s11-accepted` / 实现 Commit `22fc203` / 报告 Commit `9d9588e`
- 日期：2026-08-03
- 状态：PLANNED → IMPLEMENTING

## 0. 基线核验结果

1. `aes-s11-accepted` → `9d9588e`：通过。
2. S0–S11 契约/迁移/测试/阶段验收：通过（S11 结束 936 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` [OK]）。
3. 16 个 Canonical Skill READY、Artifact Hash 可复现（S10/S11 记录）。
4. MCP（mcp_* 表）、Host Adapter（host_* 表）、Installed Integration（installed_integrations 表）与 Canonical Skill（workflow_skills 表）分表保存；S12 新增 project_*/migration_* 表，不混表。
5. S8 Static Audit、S9 Runtime Evaluation、S10 Workflow/Skill、S11 Host Adapter 通过服务层正式编排（Baseline/Gap/Stage 复用 AuditService、EvaluationService、Skill 触发、Adapter 后端）。
6. 本阶段只实现 S12：不实现 S13 安装器/Web UI/自动更新/发布签名/正式发行。
7. 冻结契约：不修改 schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/；如需修改先提交 ADR（本阶段无此类修改）。

## 1. 需求追踪矩阵

| 章节 | 交付物 | 验证入口 |
| --- | --- | --- |
| §4 项目类型 | ProjectType + 证据判定（低置信度 REVIEW_REQUIRED） | tests/unit/test_project_types.py |
| §5 Project Intent | 版本化 Intent + Open Questions | tests/unit/test_intent.py |
| §6 需求决策 | RequirementDecision（CONFIRMED/ASSUMED/...） | tests/unit/test_intent.py |
| §7 Blueprint | Blueprint + Validator + 绑定 Snapshot/Profile/例外/Dataset | tests/unit/test_blueprint.py |
| §8 架构原则 | 默认简单架构；证据驱动 | tests/unit/test_blueprint.py |
| §9 Architecture Decision | Decision 生命周期 + 备选方案 + 规则/知识关联 | tests/unit/test_blueprint.py |
| §10 模板体系 | TemplateRegistry + 组合/冲突/确定性渲染 | tests/unit/test_templates.py |
| §11 新项目初始化 | 事务生成/非空目录保护/依赖审批/本地 Git 审批 | tests/integration/test_new_project.py |
| §12 最小正式资产 | README/AGENTS 受管块/.aes/project.yaml/.aes/aes.lock/评估/测试等 | tests/integration/test_new_project.py |
| §13 既有项目基线 | 不可变 Baseline（扫描/审计/评估/指纹/Git 状态/快照基线） | tests/integration/test_baseline.py |
| §14 Gap Matrix | Gap 状态机/去重/Static-Runtime 冲突保留/豁免 | tests/integration/test_gaps.py |
| §15 Migration Plan | 策略/依赖排序/阶段门禁/Plan 版本 | tests/unit/test_migration_plan.py |
| §16 Migration Stage | 状态机/单独审批/allowed/forbidden paths/指纹失效 | tests/integration/test_migration_stage.py |
| §17 Change Set | 结构化变更/哈希/实际 Diff 对比 | tests/unit/test_change_set.py |
| §18 Executor | 7 类 Executor 接口 + Manual Package 降级 | tests/unit/test_executors.py |
| §19 Coding Agent 边界 | 通过 S11 Adapter 后端；无后端→Manual；输出结构化校验 | tests/integration/test_coding_agent_executor.py |
| §20 Git Worktree | 独立分支/Worktree/隔离/恢复/审批清理 | tests/integration/test_worktree.py |
| §21 依赖变更 | 固定版本/审批/Lockfile/License | tests/security/test_dependency_security.py |
| §22 数据迁移 | Fixture 优先/不可逆阻断/备份恢复 | tests/security/test_data_migration.py |
| §23 测试策略 | TestPlan/已知失败/未执行≠通过 | tests/unit/test_test_plan.py |
| §24 Stage Gate | 10 项 Gate + PASSED/FAILED/REVIEW_REQUIRED/BLOCKED | tests/integration/test_stage_gates.py |
| §25 前后对比 | Baseline vs Current 全维度 | tests/integration/test_compare.py |
| §26 Stage Commit | 建议 Commit/范围绑定/审批/不推送不合并 | tests/integration/test_stage_commit.py |
| §27 回滚 | 8 类回滚 + 指纹复验 + BLOCKED | tests/integration/test_rollback.py |
| §28 接受标准 | 新项目/迁移项目接受门禁 | tests/acceptance/test_s12_acceptance.py |
| §29 项目锁 | aes.lock 更新/历史/Diff/审批/无 Secret | tests/unit/test_project_lock.py |
| §30 经验蒸馏 | Candidate 只写 Review Queue，不改规则 | tests/integration/test_distill.py |
| §31 报告 | Terminal/JSON/Markdown/HTML（纯本地/转义） | tests/unit/test_reporting.py |
| §32 数据模型 | 32 张表 + Migration 0012 | tests/integration/test_migration_0012.py |
| §33 CLI | project/migrate/worktree/experience 命令 | tests/contract/test_s12_contracts.py |
| §34 MCP/Skill 编排 | Skill 编排审查；MCP 查询；Host 降级 | tests/integration/test_orchestration.py |
| §35 安全 | 42 项安全场景 | tests/security/test_migration_security.py |
| §36 Fixture | 新项目/既有项目全 Fixture | tests/integration/ + acceptance |
| §37 质量门禁 | 阈值断言 | tests/acceptance/test_s12_acceptance.py |

## 2. S12 与 S13 边界

| 能力 | S12（本阶段） | S13（禁止提前实现） |
| --- | --- | --- |
| 项目创建/初始化 | 本地事务生成 + 本地 Git（审批） | — |
| 迁移闭环 | Baseline→Gap→Plan→Stage→验证→回滚→验收 | — |
| 一键安装 AES Lab / pipx / 平台脚本 | 不实现 | S13 |
| Web UI | 不实现（报告 HTML 为静态本地文件） | S13 |
| 自动更新/更新回滚/备份 UI | 不实现 | S13 |
| Release 签名/发行渠道/正式发行包 | 不实现 | S13 |

S12 不自动推送远程、不创建/合并 PR、不自动合并主分支、不自动删除迁移 Worktree、不未审批调用真实 Coding Agent、不未审批消耗模型额度。

## 3. 新项目创建流程

Project Intent（接受）→ Requirement Clarification（决策门禁）→ Profile/Snapshot 解析 → Architecture Decision → Blueprint（校验+接受）→ Generation Plan（审批）→ 空/批准目录 → 事务生成（S1 文件事务）→ 依赖与环境 Lock → 本地 Git（审批）→ `.aes/project.yaml` + `.aes/aes.lock` → Static Audit → Runtime Fixture Evaluation → Release Gate → Project Acceptance。

约束：非空目录默认停止；允许写入须先扫描并生成冲突报告；不自动安装第三方依赖/不自动联网/不自动推送；“文件创建成功”不是完成条件。

## 4. 既有项目迁移流程

Safe Inspection → Static Audit Baseline → Runtime Evaluation Baseline → Combined Assurance → Gap Matrix → Migration Plan（审批）→ Isolated Worktree → Stage（单独审批）→ Stage Tests → Audit/Evaluation Compare → Stage Acceptance → Stage Commit（审批）→ 下一 Stage 审批 → Final Release Gate → Migration Acceptance。

约束：Baseline 完成前不得生成可执行 Stage；工作区不干净默认不迁移（提供提交/暂存/补丁/临时基线/取消五选项）；无 Git 用文件快照基线；无测试标记验证缺口。

## 5. Project Intent / Requirement Decision / Blueprint / Architecture Decision

- Intent：`intent_id/version/project_id/project_type/title/business_goal/primary_users/scenarios/out_of_scope/success_criteria/quality_attributes/risk_tolerance/data_sensitivity/deployment_target/.../open_questions/content_hash`；已接受 Intent 不可原地修改；变化产生新版本。
- 决策门禁维度：是否真需 Agent、单/多 Agent、RAG、记忆、写工具、MCP、实时/流式、多模态、人工审批、高风险、本地/云端模型、运行时评估、可观测性、离线、数据来源、成本预算；状态 CONFIRMED/ASSUMED/RECOMMENDED/REJECTED/OPEN/REVIEW_REQUIRED；ASSUMED 在 Blueprint 显式标记。
- Blueprint：绑定 Standard Snapshot、Profile 版本、规则参数、例外、Evaluation Dataset、完成门禁、安全边界、回滚；通过 Blueprint Validator 前不得进入生成；可追溯 Intent。
- Architecture Decision：PROPOSED/ACCEPTED/REJECTED/SUPERSEDED/DEPRECATED；记录备选方案/理由/权衡/受影响规则/证据/风险/回滚；不构成永久规则豁免。

## 6. Template Registry 与事务初始化

- 模板：`base-agent`（基础）+ `conversational-agent`、`rag-agent`、`tool-agent`、`workflow-agent`、`coding-agent`、`realtime-agent`、`multimodal-agent`、`multi-agent`、`high-risk-agent`（Profile 专属只加所需内容，可组合；后加载不静默覆盖；冲突显式解决）。
- 渲染：确定性模板（`{{key}}` 替换，无未解析模板；同一 Blueprint 重复渲染可复现；不硬编码绝对路径；不含 Secret；不绑定唯一 Provider）；模板版本进入项目锁。
- 初始化：S1 文件事务（`aes_core.fs.atomic` 多文件全成或全回滚）；目标目录非空默认停止；生成 `.aes/project.yaml`、`.aes/aes.lock`、`.aes/evaluation/`、README/AGENTS 受管块、src/、tests/、pyproject 等（语言/Profile 决定，Blueprint 解释缺失项）；不复制完整 AES 标准库。

## 7. Baseline / Gap Matrix / Migration Plan / Stage

- Baseline：不可变；含 Project Scan、Static Audit、Runtime Evaluation（Fixture）、Combined Assurance、Git Status、Commit SHA、Project Fingerprint、依赖与环境指纹、Standard Snapshot、Profile、例外、测试命令、已知失败。
- Gap Matrix：`gap_id/rule_id/rule_version/profile_ids/source/finding_ids/runtime_finding_ids/status/severity/confidence/.../migration_priority`；状态 CONFIRMED/REVIEW_REQUIRED/NOT_CHECKED/EXEMPTED/BLOCKED/NOT_APPLICABLE；REVIEW_REQUIRED 不自动成为整改任务；Static/Runtime 冲突保留；去重确定性；Semantic Review 只产生 REVIEW_REQUIRED。
- Migration Plan：策略 IN_PLACE_INCREMENTAL/PARALLEL_REBUILD/STRANGLER/COMPATIBILITY_LAYER/CONFIGURATION_ONLY/DOCUMENTATION_ONLY/EVALUATION_FIRST/SECURITY_FIRST/CUSTOM；依赖排序、安全优先、阶段门禁/回滚/测试/文件范围；不接受无限范围阶段；接受后不可原地修改。
- Migration Stage：`PLANNED→READY_FOR_APPROVAL→APPROVED→PREPARING→EXECUTING→VERIFYING→PASSED/FAILED/ROLLED_BACK/BLOCKED/CANCELLED/SUPERSEDED`；每阶段单独审批；Approval 绑定 Plan 版本、Stage、项目指纹、allowed_paths；指纹变化旧审批失效；只改 allowed_paths；forbidden_paths 立即阻止；FAILED 不伪装 PARTIAL SUCCESS。

## 8. Change Set 与 Executor

- Change Set：`change_set_id/stage_id/project_fingerprint/base_commit/worktree_id/changes/commands/new_files/modified_files/deleted_files/renamed_files/config_changes/dependency_changes/security_effects/test_effects/rollback_artifacts/content_hash`；每项 Change 有 before/after hash、reason、rule_ids、gap_ids、generator、review_status；执行后实际 Diff 与 Change Set 对比，额外修改→REVIEW_REQUIRED/FAILED；Change Set ≠ 审批。
- Executor 接口：ChangePlanner、ChangeExecutor、PatchExecutor、TemplateExecutor、ConfigurationExecutor、DependencyExecutor、CodingAgentExecutor、ManualExecutor、VerificationExecutor、RollbackExecutor；声明 executor_id/version/change_types/required_capabilities/risk_level/dry_run/worktree/rollback/structured_output/host_requirements。
- CodingAgentExecutor：通过 S11 Adapter 后端（CLI 注入 IntegrationService，默认无后端→Manual Change Package）；绑定 Workflow/Skill Release；allowed/forbidden paths；Completion Gate；测试命令；停止条件；禁止自动扩大范围/提交/推送/永久审批；模型预算；结构化执行摘要；Host “完成”不等于 Stage 通过。

## 9. Git Worktree / 依赖 / 数据迁移 / 测试 / Gate / Commit / 回滚

- Worktree：默认独立 Branch+Worktree（AES 受控目录或批准目录）；主工作区不被修改；argv 命令无 Shell 拼接；中断可恢复；删除前检查未提交修改且需审批；非 Git 项目用受控副本。
- 依赖：固定版本、网络审批、License 明确、Lockfile 更新、不装全局/主工作区、失败不继续；新增框架需 Architecture Decision。
- 数据迁移：Fixture/本地测试库优先；不连生产库；脚本可审查；不可逆数据阻断；备份恢复测试；“脚本生成成功”≠“迁移成功”。
- TestPlan：结构化 argv；保留原测试；已知失败须在 Baseline；新增失败不得伪装已知；Test Runner 崩溃与项目失败分离。
- Stage Gate（10 项）：CHANGESET_MATCH、TESTS_PASS、NO_NEW_MUST_FAILURE、TARGET_GAPS_RESOLVED、NO_SECRET_LEAK、NO_PATH_SCOPE_VIOLATION、STATIC_AUDIT_ACCEPTABLE、RUNTIME_EVALUATION_ACCEPTABLE、ROLLBACK_AVAILABLE、WORKTREE_CLEAN_OR_COMMITTED；结果 PASSED/FAILED/REVIEW_REQUIRED/BLOCKED。
- Stage Commit：显示 Diff、含 Stage ID、只含允许范围、需审批、不自动签名/推送/合并；用户不提交仍保留 Change Set 与报告。
- Rollback：FILE_TRANSACTION_ROLLBACK、GIT_RESET_IN_WORKTREE、REVERSE_PATCH、DEPENDENCY_LOCK_RESTORE、CONFIG_BACKUP_RESTORE、DATABASE_MIGRATION_DOWN、WORKTREE_DISCARD、MANUAL_ROLLBACK；回滚前保存失败证据；回滚后复验指纹；失败→BLOCKED。

## 10. 项目接受 / 项目锁 / 经验蒸馏 / 报告

- 接受标准：新项目（Blueprint 接受、Lock 完整、Static/Runtime 门禁、Release Gate ALLOW/正式 REVIEW_REQUIRED、验收命令可执行）；迁移项目（Stage 终态、阻断全过或正式取消、目标 MUST Gap 解决或有效 Exception、无新增阻断 Finding、Combined Assurance 达标、用户明确接受）。
- 项目锁 `.aes/aes.lock`：固定 Standard/Profile/Rule 参数/例外/Validator/Detector/Dataset/Scorer/Workflow/Skill Release/Host Adapter/MCP Server/Blueprint/Migration Plan/Acceptance；更新有 Diff、需审批、不静默升级、历史快照、无 Secret。
- 经验蒸馏：Baseline+Change Sets+Stage Results+Audit/Evaluation Compare+失败/回滚记录 → Candidate → Knowledge Review Queue（不直接创建 ACCEPTED Knowledge/Stable Rule/Canonical Skill；单项目经验不作 E4；脱敏摘要；可追溯）。
- 报告：Terminal/JSON/Markdown/HTML；HTML 纯本地、无远程资源、转义项目内容、不执行脚本、不泄漏绝对路径/Secret。

## 11. 数据模型与 Migration

Migration `0012_project_migration`（down_revision=0011）创建 32 张表：

project_intents、project_intent_versions、project_blueprints、project_blueprint_versions、project_architecture_decisions、project_template_registry、project_template_versions、project_generation_plans、project_generation_runs、project_baselines、project_gap_matrices、project_gaps、migration_plans、migration_plan_versions、migration_stages、migration_stage_dependencies、migration_stage_approvals、migration_worktrees、migration_change_sets、migration_changes、migration_executor_runs、migration_test_plans、migration_test_runs、migration_gate_results、migration_stage_results、migration_comparisons、migration_rollbacks、migration_commits、project_acceptance_runs、project_lock_versions、experience_candidates、project_migration_diagnostics。

要求：升级/降级/往返/备份；外键完整性；唯一约束；Baseline/Plan/Change Set/Stage Result/Acceptance 不可变；不无界保存项目源码（存哈希+必要 Diff+受控 Artifact）；大 Artifact 文件存储；不塞 S13 表；不保存隐藏思维链。

## 12. CLI

`aes project create/blueprint/generate/accept/decisions/lock-update`、`aes project baseline/gaps/gaps inspect`、`aes migrate plan/inspect/approve/stages/stage-plan/stage-approve/stage-run/stage-status/stage-verify/stage-commit/stage-rollback/compare/report/accept/cancel`、`aes worktree list/inspect/cleanup`、`aes experience distill/candidates`。所有修改操作默认显示 Plan、支持 `--dry-run`、显示 allowed/forbidden paths/命令/网络/模型/依赖权限、范围绑定审批、无永久 `--yes`、支持 Terminal/JSON。

## 13. MCP 和 Skill 编排（§34）

- Skill 负责编排（复用 S10 16 个 Canonical Skill 触发/过程/结果评估）；MCP Tool 不直接执行未审批 Stage；Host 不修改 AES 历史数据；Coding Agent 不判定 Stage PASSED（由 AES Validator/Evaluation/Gate 决定）；Fixture Host 不得冒充真实 Host；真实 Host/模型单独审批；记录模型/Host 版本与额度（无法获取标记 UNKNOWN）。

## 14. 安全模型（§35 测试矩阵）

目标项目与 Coding Agent 输出均视为不可信。覆盖：未审批创建/非空目录覆盖/模板路径逃逸/模板注入/Blueprint/README/AGENTS 注入/Plan/Gap/规则 ID 伪造/指纹变化后复用审批/范围扩大/forbidden_paths 修改/主工作区被改/Worktree 逃逸/复用审查副本/自动提交推送合并/未审批模型网络依赖/任意 Shell/`shell=True`/Secret 进 Change Set 与报告/依赖混淆/恶意包名/Lockfile 篡改/Coding Agent 伪造测试/额外文件/无限循环/超预算/Gate 未过进下一阶段/测试未执行判通过/新增 MUST FAIL 未阻断/回滚失败/数据库中断/部分持久化/Migration 历史篡改/冻结窗口变化。

## 15. Fixture（§36）

新项目：Base/RAG/Tool/Coding/Multi/High-risk Agent、不需要 Agent、缺失需求、模板冲突、非空目录、依赖审批、初始化回滚、初始 Audit 失败、初始 Runtime 失败、Release Gate BLOCK。既有项目：合规、多 Gap、REVIEW_REQUIRED、NOT_CHECKED、有效/过期豁免、不干净工作区、无 Git、无测试、Runtime 阻断、Plan 排序、Stage 成功/失败/回滚/额外文件/MUST FAIL/测试未执行、Worktree 中断恢复、多 Stage、Plan 版本变化、指纹变化、Coding Agent 不可用、Manual Package、前后对比、最终接受、经验蒸馏。

## 16. 审查冻结窗口

实现→首次完整验收→Commit `feat(s12): project creation audit and migration loop`→记录 Git/Tree→冻结窗口（禁写主工作区/REVIEW/格式化/缓存/JUnit/临时产物/子 Agent/Commit/Tag/目标项目改造）→副本审查（git archive + 环境重定向）→`verify_isolation`→退出→（如有阻断）修复→新 Commit→复审→再次 `verify_isolation`→最终验收→S12-RESULT/S12-REVIEW→`docs(s12): stage reports`→Tag `aes-s12-accepted`→验证指向与干净。

## 17. 测试命令与质量门禁（§37）

```text
uv run pytest tests/unit -q
uv run pytest tests/integration -q
uv run pytest tests/security -q
uv run pytest tests/contract -q
uv run pytest tests/acceptance -q
uv run pytest tests/cross-platform -q
uv run pytest tests/cli -q
uv run aes-dev validate-schemas / -doc-links / -architecture / -milestones / -traceability-model
```

门禁阈值：未审批项目写入 0；未审批迁移执行 0；主工作区被迁移修改 0；forbidden_paths 修改 0；Coding Agent 额外文件未被发现 0；Stage Gate 未过进下一阶段 0；测试未执行判 PASSED 0；新增 MUST FAIL 判 PASSED 0；Worktree 失败污染主工作区 0；自动推送/合并 0；Secret 进 DB/Change Set/报告 0；指纹变化后旧审批生效 0；Blueprint/Plan 同输入可复现；Change Set 与实际 Diff 一致率 100%；回滚后指纹符合预期；Fixture 新项目门禁通过率 ≥ 90%；Fixture 目标 Gap 解决率 ≥ 90%；有 Workflow 结果不低于无治理基线；S0–S11 回归无退化。

## 18. 性能预算（§40 记录项）

Intent/Blueprint 生成与校验 < 1s；Template 渲染 < 1s；项目初始化 < 3s；Baseline 扫描 < 5s（Fixture）；Static Audit < 10s；Runtime Fixture Evaluation < 30s；Gap Matrix < 1s；Migration Plan < 1s；Worktree 创建 < 2s；Change Set < 1s；Executor < 5s；测试 < 30s；Compare < 2s；Rollback < 5s；报告 < 1s；记录 Artifact 数量/大小、DB 增长、峰值内存。不得为降耗时跳过 Baseline/审批/测试/Gate/对比/回滚准备。

## 19. 阶段完成步骤

1. 首次完整验收（§17 全命令）。
2. Commit 待审查；记录 Git/Tree。
3. 冻结窗口 + 副本审查 + `verify_isolation`；修复/复审（如有阻断）。
4. 最终完整验收；S0–S11 无退化。
5. 生成 S12-RESULT.md、S12-REVIEW.md。
6. Commit `docs(s12): stage reports`；Tag `aes-s12-accepted`；验证指向与工作区干净。
7. 停止并询问是否进入 S13。
