# S13 Execution Control and Observability Repair

- 日期：2026-08-06
- 目标：配置可管理 → 启动前校验 → 执行可观察 → 任务可控制 → 失败可恢复 → Finding 可重新进入治理闭环
- 范围：不进入 S14、不新增 Host/Provider、不发布 Stable、不创建 Tag、不合并 main

## 最终成功标准

```text
S13 EXECUTION CONTROL VERIFIED
Execution Profile Editing: PASS
Profile Snapshot Versioning: PASS
Unified Budget Rules: PASS
Budget 100 Execution: PASS
Preflight Validation: PASS
Task Cancel/Void/Retry: PASS
Finding Retry Workflow: PASS
Onboarding Provider State: PASS
Execution Timeline: PASS
Prompt and Event Clarity: PASS
Stall Detection: PASS
No Terminal Flashing: PASS
Restart Persistence: PASS
Installer/Portable: PASS
S13 Regression: PASS
S14: NOT_STARTED
Stable: PAUSED
```

---

## 一、Execution Profile Editing: PASS

执行方案创建后可查看、编辑、复制、启用/禁用、删除，并查看引用它的任务与最终生效配置：

- 后端：`PATCH /e3/execution-profiles/{id}`（编辑，版本 +1）、`POST .../copy`、`POST .../enabled`、`DELETE .../{id}`（被任务引用时 409 阻断，附可操作提示）、`GET .../references`（引用任务 + 生效配置）、`GET /e3/execution-profiles/{id}`（单条）。
- 前端：`ExecutionProfiles.tsx` 每张卡片显示版本 / 更新时间 / 启用徽标 + 编辑 / 复制 / 启停 / 删除 / 生效配置按钮；编辑对话框在被任务引用时提示影响范围。
- 编辑已固化的快照不影响正在执行或历史任务。

## 二、Profile Snapshot Versioning: PASS

- 任务启动时固化 `task_runs.profile_snapshot`（迁移 0020，完整执行方案 JSON + `_frozen_at`）。
- `_execute_round` 使用快照（预算 / Host / 模型来源 / 控制模式），不再读取实时执行方案——运行中修改方案不改变当前任务。
- 方案编辑版本 +1；页面与运行详情显示方案版本、更新时间及任务实际使用的快照。
- 验证（打包态 scenario 2）：运行完成后把方案预算 100 改为 90，运行快照仍为 100，方案新版本预算 90。

## 三、Unified Budget Rules: PASS

真实问题修复（UI 可存 100 → 后端仅允许 20 → 任务无法运行）：

- 建立唯一规则源 `aes_api.e3.config`：`MIN_MODEL_REQUESTS=1 / MAX_MODEL_REQUESTS=100 / DEFAULT=20` + `validate_budget()`。
- 统一消费方：前端表单（读取 `GET /e3/budget-rules`）、执行方案创建/编辑（`validate_budget` 拒绝越界并解释）、`approve_plan`（>100 拒绝）、`PolicyEngine.validate_plan`（>100 拒绝）、`HostExecutionRequest` / Supervisor / Retry 默认值。
- UI 在保存前阻止非法预算并解释（预算输入 max=规则上限；超限提示"超过统一预算上限，保存会被拒绝"）。
- 系统支持 100，后端真实允许执行（scenario 1：预算 100 方案保存、编辑并成功执行，pytest exit 0）。

## 四、Budget 100 Execution: PASS

打包态真实执行：创建预算 100 的执行方案 → 保存（v1）→ 编辑（v2）→ 启动任务 → `COMPLETED`，快照预算 100，`test exit 0`。自动化：`test_profile_edit_version_copy_enable_and_budget_100`。

## 五、Preflight Validation: PASS

任务启动前 Preflight（`_preflight`）：执行方案存在且启用（仅当显式指定）/ Host 可用 / 模型配置有效（AES_MANAGED 校验连接或确定性离线）/ 预算合法 / 文件范围合法 / 测试命令合法 / 权限合法（禁 commit/push）。

- Preflight 失败**不创建 RUNNING Run**：任务进入终态 `FAILED_CONFIGURATION` / `FAILED_PRECHECK`，返回 409 `PREFLIGHT_FAILED` + 可操作错误。
- 验证（scenario 3 + 自动化）：预算 101 保存被拒（400）；禁用方案后启动 → 409 且 `runs==0`、任务 FAILED_CONFIGURATION；重新启用后可正常启动。

## 六、Task Cancel/Void/Retry: PASS

任务与 Run 生命周期：

- 取消（`cancel_run`，记录原因/操作者/时间）、作废（`void_task` → VOIDED 终态，释放 Finding）、归档（`archive_task`）、重新运行（既有"再次运行"）、克隆为新任务（`clone_task`，保留 `parent_task_id`）、修正配置后重试（Preflight 修正后重新启动）。
- 终态补齐：`CANCELLED / VOIDED / FAILED_CONFIGURATION / FAILED_PRECHECK`。
- 取消真正终止 Host 子进程与监控线程（`cancel_event` 触发 + Windows `taskkill /T /F` 进程树）。
- 前端：TaskDetail 生命周期工具栏（作废/归档/克隆为新任务）+ 取消原因提示。
- 验证（scenario 4 + 自动化）：取消运行中任务 → CANCELLED + `cancelled_reason`；作废/归档/克隆均达终态。

## 七、Finding Retry Workflow: PASS

- Finding 不被失败/作废任务永久占用：ACTIVE/RUNNING 禁止重复创建、COMPLETED 保持关联、FAILED/CANCELLED/VOIDED 允许重新生成修复任务（`create_fix_task` 解锁 + `link_findings_to_task(releasable_task_ids)` 重链）。
- 保留完整关联历史：新增 `finding_task_attempts`（迁移 0020），`findings.task_id` 为当前尝试，旧证据/旧关联永不删除。
- 审查页：查看关联任务、作废失败任务（释放 Finding）、重新生成修复任务、Attempt 历史展示。
- 验证（scenario 5 + 自动化）：作废失败任务后同一 Finding 再次创建 → 新任务（attempt 2）、attempt 历史 [1,2]、Finding 指向新任务。

## 八、Onboarding Provider State: PASS

- 首次引导 Provider 步骤改为**真实条件计算**：至少一个已启用的真实（非确定性）模型连接 + 测试成功或明确允许未测试（`allow_untested`）+ 已分配所需模型角色（purpose planning/any）。
- 保存/测试/启用/禁用/删除/改默认后立即重算（服务端实时计算，不依赖浏览器临时状态）；重启后一致。
- 页面说明缺哪一步：如"模型连接已创建，但尚未设置为 AES 规划模型"/"尚未创建可用的真实模型连接"/"模型连接已创建，但尚未测试（或明确允许未测试）"。
- 验证（scenario 6 + 自动化）：无连接→未完成+缺步骤说明；创建启用+allow_untested 的规划连接→立即完成；禁用→回退未完成。

## 九、Execution Timeline: PASS

- 任务详情新增结构化实时执行时间线（`ExecutionTimeline.tsx`），阶段：启动前检查 → 准备工作区 → 下发指令 → 实现（Coding Agent）→ 测试 → 独立审查 → 等待用户。
- 每个事件显示：时间 / 来源徽标 / 阶段 / 状态 / 耗时 / 消息，以及可展开的脱敏详情（文件、命令、模型请求序号、预算占用）。
- 阶段进度条 1/6…6/6。
- 事件来源明确区分：AES 下发指令（source=aes）/ Coding Agent（coding-agent）/ AES 测试执行器（aes-test-executor）/ 独立审查器（aes-reviewer）。
- 验证（scenario 7）：真实运行事件含 preflight/prepare/instruct/implement/test/review 全部阶段；来源含 4 类；模型请求事件带 `budget_used`。

## 十、Prompt and Event Clarity: PASS

- Host 内部模型请求：若无法提供完整 Prompt 绝不伪造。通用命令 Host（generic agent）的模型请求仅暴露请求序号/模型/耗时/用量；UI 显示"该模型请求由 Host 内部管理"说明（scenario 8：无伪造 prompt 字段）。
- 所有展示内容经脱敏（`redact`：Authorization Header / Bearer / sk-*/ api key / secret 一律掩码），不展示隐藏推理、Secret 或完整密钥。
- 校验：`test_run_records_runtime_resolution_and_event_sources` / `test_events_carry_review_source` / scenario 7/8。

## 十一、Stall Detection: PASS

- 长时间无事件（RUNNING 且 30s 无新事件）→ 显示"检测到执行长时间无事件"+ 可用操作（取消任务/查看最近事件），而非空白等待（`ExecutionTimeline.tsx`）。

## 十二、No Terminal Flashing: PASS

- 所有后台 Host / 测试 / 工具子进程在 Windows 使用 `CREATE_NO_WINDOW`（`_windows_hidden_flags` / hosts `_hidden_flags`），stdout/stderr 持续被 AES 捕获，取消仍 `taskkill /T /F` 终止进程树，不依赖可见终端，避免 `shell=True`，不修改用户全局终端配置。
- 仅开发者模式提供"显示调试终端"选项（`debug.show_terminal` 设置 + Settings 开发者选项卡片），默认关闭。
- 单元测试 `test_frozen_never_uses_product_exe` 覆盖解释器解析；scenario 9：冻结后端在无可见终端下完成含子进程的完整任务运行。

## 十三、Restart Persistence: PASS

- 关闭 AES 与后台进程后重启，验证（scenario 10）：任务状态、方案快照、事件（数量+来源）、Review 结论、方案版本、Finding↔任务尝试历史全部恢复（7 项全 PASS）。

## 十四、Installer/Portable: PASS

- E5 制品重建（Commit/Tree 与分支 HEAD 一致）：`dist/AES-Lab-1.0.0-rc.4-E5-win-x64-setup.exe` + `-portable.zip`。
- 冻结 `aes-lab.exe` 启动（`system health` OK，迁移 0001→0020 全链执行），10 个真实场景在冻结制品上全部通过。

## 十五、S13 Regression: PASS

- 后端全量回归（unit + integration + acceptance + contract）：PYTEST_EXIT=0。
- 新增 `tests/integration/test_execution_control.py`（6 用例）+ `tests/unit/test_runtime_resolution.py`（7 用例，沿用）+ 既有 e3/governance/reliable/config-runtime/usability/e2/onboarding/smoke 等。
- 前端：tsc + lint + vitest(17) + vite build 全通过。
- 六项 aes-dev validator PASS；品牌耦合扫描 PASS；Secret/绝对路径由 `validate-release-docs` 覆盖。

## 禁止项复核

- 未进入 S14、未新增 Host/Provider、未发布 Stable、未创建 Tag、未合并 main。
- 未删除/跳过/弱化测试；未修改验收标准迎合结果。
- 真实流程失败时保留失败状态（如 Preflight 失败进入 FAILED_CONFIGURATION 而非假完成）。
