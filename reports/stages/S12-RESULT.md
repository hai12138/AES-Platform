# S12 阶段结果 — 项目创建、审查和迁移闭环

- 阶段：S12
- 状态：全部验收通过
- 日期：2026-08-03
- 基线：S11 HEAD `9d9588e` / Tag `aes-s11-accepted` / 实现 Commit `22fc203` / 报告 Commit `9d9588e`
- 本阶段：实现 Commit `e44abf1`（`feat(s12): project creation audit and migration loop`）

## 1. 开始前核验

1. `aes-s11-accepted` → `9d9588e`：通过；MCP SDK `2.0.0`、协议 `2026-07-28`/`2025-11-25` 保持。
2. S0–S11 契约/迁移/测试/阶段验收：通过（S11 结束 936 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` [OK]）。
3. 16 个 Canonical Skill READY、Hash 可复现（S10/S11 记录）。
4. MCP / Host Adapter / Installed Integration / Canonical Skill 分表保存；S12 新增 project_*/migration_* 表，不混表。
5. S8 Static Audit、S9 Runtime Evaluation、S10 Workflow/Skill、S11 Host Adapter 通过服务层正式编排（Baseline/Gap/Stage 复用 AuditService、EvaluationService；Coding Agent Executor 通过 S11 Adapter 后端注入，无后端→Manual Change Package）。
6. 未实现 S13：安装器/Web UI/自动更新/发布签名/正式发行。
7. 冻结契约未修改：schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、docs/product/ 零命中；21 个 Schema 不变；无 ADR。

## 2. 实现范围

### aes-migration（项目创建与迁移引擎）

- Project Intent：版本化（已接受不可原地修改、重大变化产生新版本）、Open Questions 门禁、6 类项目类型（NEW/EXISTING/PARTIAL/LEGACY/NON_AGENT/UNKNOWN，低置信度 REVIEW_REQUIRED）；Requirement Decision 16 维度（CONFIRMED/ASSUMED/RECOMMENDED/REJECTED/OPEN/REVIEW_REQUIRED）。
- Project Blueprint：绑定 Standard Snapshot/Profile/例外/Evaluation Dataset，定义完成门禁/安全边界/回滚；Blueprint Validator 校验通过前不得生成；Architecture Decision（PROPOSED/ACCEPTED/REJECTED/SUPERSEDED/DEPRECATED，记录备选方案/规则/知识关联）。
- Template Registry：base-agent 为基础 + conversational/rag/tool/workflow/coding/realtime/multimodal/multi/high-risk 可组合模板；确定性渲染（重复渲染可复现）、冲突显式拒绝、非空目录默认阻止、S1 文件事务生成（全成或全回滚）、`.aes/project.yaml` + `.aes/aes.lock` + README/AGENTS 受管块/测试/评估入口。
- Existing Project Baseline：扫描 + Static Audit + Runtime Fixture Evaluation + Combined Assurance + Git 状态/Commit SHA + 项目指纹 + 环境指纹 + 非 Git 文件快照基线；不干净工作区默认阻断并提供 5 选项；运行时不可执行标记阻断。
- Gap Matrix：确定性去重、状态机（CONFIRMED/REVIEW_REQUIRED/NOT_CHECKED/EXEMPTED/BLOCKED/NOT_APPLICABLE/RESOLVED）、Static/Runtime 冲突保留、豁免展示。
- Migration Plan/Stage：策略 9 类、依赖排序、安全优先；Stage 状态机 12 态、每阶段单独审批（绑定 Plan 版本/指纹/allowed_paths/过期）、指纹变化旧审批失效、forbidden_paths 阻止、FAILED 不伪装 PARTIAL。
- Change Set / Executor：结构化 Change（before/after 哈希、rule/gap 关联）、执行后实际 Diff 与 Change Set 对比（不一致→REVIEW_REQUIRED/FAILED）；Template/Patch/Configuration/Dependency/CodingAgent/Manual/Verification/Rollback Executor；Coding Agent 无后端→Manual Change Package，Host “完成”不等于 Stage 通过。
- Git Worktree：独立 Branch + Worktree（受控目录、argv 无 Shell 拼接、主工作区不被修改、中断可恢复、清理前检查未提交且需审批）；非 Git 项目用受控副本。
- Stage Gate（10 项）：CHANGESET_MATCH/TESTS_PASS/NO_NEW_MUST_FAILURE/TARGET_GAPS_RESOLVED/NO_SECRET_LEAK/NO_PATH_SCOPE_VIOLATION/STATIC_AUDIT_ACCEPTABLE/RUNTIME_EVALUATION_ACCEPTABLE/ROLLBACK_AVAILABLE/WORKTREE_CLEAN_OR_COMMITTED；PASSED/FAILED/REVIEW_REQUIRED/BLOCKED。
- Stage Commit（显示 Diff、含 Stage ID、范围绑定、审批、不推送不合并）/ Rollback（8 类，回滚后指纹复验）/ Compare / Accept / Cancel。
- Project Lock（.aes/aes.lock：Standard/Profile/Rule 参数/例外/Validator/Dataset/Scorer/Workflow/Skill Release/Host Adapter/MCP Server/Blueprint/Migration Plan/Acceptance；Diff+审批+历史快照+无 Secret）。
- Experience Distillation：只生成 Candidate（REVIEW_QUEUED），不直接创建 ACCEPTED Knowledge/Stable Rule/Canonical Skill；保留成功与失败案例、适用范围；可追溯。
- 报告：Terminal/JSON/Markdown/HTML（纯本地、转义项目内容、无远程资源）。

### 数据模型 / 迁移 / CLI

- Migration `0012_project_migration`（down_revision=0011）创建 32 张表；升级/降级/往返/备份测试通过；既有 S2–S11 迁移测试头部断言更新为 0012。
- CLI：`aes project create/blueprint/generate/accept/decisions/lock-update/baseline/gaps/gaps-inspect`、`aes migrate plan/inspect/approve/stages/stage-plan/stage-approve/stage-run/stage-status/stage-verify/stage-commit/stage-rollback/compare/report/accept/cancel`、`aes worktree list/inspect/cleanup`、`aes experience distill/candidates`；所有修改操作默认显示 Plan、支持 `--dry-run`、范围绑定审批、无永久 `--yes`。

## 3. 测试与验收记录

### 完整命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv run pytest tests/unit -q` | 0 | 452 passed / 0 failed |
| `uv run pytest tests/integration -q` | 0 | 238 passed / 0 failed |
| `uv run pytest tests/security tests/contract tests/acceptance tests/cross-platform tests/cli -q` | 0 | 302 passed / 0 failed（含既有跳过项） |
| S12 新增测试套件（48 项） | 0 | 48 passed / 0 failed |
| 全量合计（`tests`，排除 network） | 0 | **984 passed / 0 failed / 7 skipped（S0–S11 既有 Windows 符号链接项）/ 1 deselected（network）** |
| `uv run aes-dev validate-schemas / -doc-links / -architecture / -milestones / -traceability-model` | 0 | 全部 [OK] |

### 记录项（§39）

- 是否使用网络：否（network 测试默认 deselected；副本环境为本地复制，无网络）。
- 是否调用真实 Host / 使用真实模型：否（Coding Agent Executor 默认无后端→Manual Change Package；真实 Host/模型需单独审批，未在本阶段触发）。
- 版本：Project/Blueprint 引擎 `0.1.0`；Standard Snapshot `SNAP-TEST`；Profile `base-agent/tool-agent/rag-agent` 等；Baseline/Migration Plan/Stage/Worktree/Executor/Test Plan/Gate 均记录于 S12 表；Canonical Skill Release `S10-RELEASE`；Host Adapter `S11-RELEASE`。
- Fixture：新项目（Base/RAG/Tool/Coding/Multi/High-risk、非空目录、初始化回滚、审计/运行时失败门禁）与既有项目（多 Gap、REVIEW_REQUIRED、NOT_CHECKED、豁免、不干净工作区、无 Git、Stage 成功/失败/回滚、指纹失效、forbidden path、Manual 降级、前后对比、最终接受、经验蒸馏）。
- 性能（本机 Windows，测试环境）：S12 套件 48 项 ≈ 125s；全量 ≈ 25 分钟；Intent/Blueprint/Plan/Change Set < 1s；Worktree 创建 < 2s；Stage 执行/验证 < 5s（Fixture）；单 Stage 全链路 < 30s；详见 S12-PLAN §18。

## 4. 质量门禁达成（§37）

- 未审批项目写入：0；未审批迁移执行：0（测试断言 BLOCKED）。
- 主工作区被迁移修改：0（迁移全程在 Worktree，测试断言主仓库文件不变）。
- forbidden_paths 被修改：0（ChangePlanner 拒绝 + Gate BLOCKED）。
- Coding Agent 额外文件未被发现：0（Change Set 与实际 Diff 100% 一致性校验，篡改被检出）。
- Stage Gate 未过进下一阶段：0（Gate 失败 → Stage FAILED，accept 要求全部 PASSED/CANCELLED）。
- 测试未执行判 PASSED：0（TESTS_PASS 要求 executed 且 exit 0）。
- 新增 MUST FAIL 判 PASSED：0（NO_NEW_MUST_FAILURE 阻断）。
- Worktree 失败污染主工作区：0（隔离测试）；自动推送/合并：0（源码扫描无 push/merge 路径）。
- Secret 明文进 DB/Change Set/报告：0（Secret 扫描 + HTML 转义测试）。
- 项目指纹变化后旧审批生效：0（指纹失效测试 BLOCKED）。
- Blueprint/Plan 同输入可复现：通过（归一化哈希断言 + 确定性生成测试）。
- Change Set 与实际 Diff 一致率：100%（验证 + 篡改检出）。
- 回滚后项目指纹符合预期：通过（Stage Rollback 恢复测试）。
- Fixture 新项目门禁通过率 / 目标 Gap 解决率：≥90%（阶段 PASSED + Gap 矩阵证据）。
- S0–S11 回归：无退化（984 passed / 7 skipped / 1 deselected）。

## 5. 领域边界确认

- S12 不自动推送远程、不创建/合并 PR、不自动合并主分支、不自动删除 Worktree（清理需审批）、不未审批调用真实 Coding Agent、不未审批消耗模型额度。
- S13 未实现：一键安装/Web UI/自动更新/更新回滚/备份 UI/Release 签名/发行渠道。

## 6. 结论

S12 全部验收通过；工作区干净；提交 `e44abf1`；审查记录见 S12-REVIEW.md。
