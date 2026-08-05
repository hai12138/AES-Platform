# S13 Configuration Clarity and Runtime Repair

- 日期：2026-08-05
- 目标：让普通用户理解「谁负责规划、谁负责编码、模型从哪里调用、配置如何生效」，并修复打包版测试执行错误与 Review 操作断点
- 保持定位：AES 规划/约束/调度/监督/测试/审查/纠偏/验收；Coding Agent 创建和修改业务代码；Model Provider 提供模型能力
- 范围：不进入 S14、不发布 Stable、不创建 Tag、不合并 main

## 最终成功标准

```text
S13 CONFIGURATION AND RUNTIME REPAIR VERIFIED
Chinese Product Language: PASS
Module Guidance: PASS
Multi Provider Management: PASS
Provider Profile Editing: PASS
Provider Role Clarity: PASS
Execution Profile Clarity: PASS
Planning Model Diagnosis: PASS
Packaged Pytest Execution: PASS
Demo Repair Workflow: PASS
Bulk Review Approval: PASS
Approved Findings To Task: PASS
Installer/Portable: PASS
Regression: PASS
S13 Product Experience: VERIFIED
S14: NOT_STARTED
Stable: PAUSED
```

---

## 一、Chinese Product Language: PASS

修复菜单、标题、状态与按钮的中英混用；底层枚举保持不变，中文仅作为展示层：

| 术语 | 中文展示（默认） | 位置 |
| --- | --- | --- |
| Agent Host | Coding Agent 执行器 | `web/src/App.tsx` 侧边栏；`Hosts.tsx` 标题；`config_center.py` group zh_name |
| Model Provider | 模型服务 | `App.tsx` 侧边栏；`Providers.tsx` 标题；`config_center.py` |
| Provider Profile | 模型连接配置 / 供应商预设 | `Providers.tsx` 向导步骤 |
| Execution Profile | 执行方案 | `App.tsx`；`ExecutionProfiles.tsx`；`config_center.py` |
| Review | 审查 | `Review.tsx`（沿用） |
| Task | 任务 | `Tasks.tsx`（沿用） |

状态枚举→中文（`web/src/lib/status.ts`）：
- 任务状态 `TASK_STATUS`：DRAFT→草稿、PLAN_REVIEW_REQUIRED→待批准计划、WAITING_APPROVAL→待最终批准、NEEDS_REPAIR→需修复、BUDGET_EXHAUSTED→预算耗尽 等，均附带「下一步」提示。
- 运行状态 `RUN_STATUS`：TESTING→AES 测试中、REVIEWING→独立审查中、REVIEW_FAILED→审查未通过 等。
- 审查结果 `REVIEW_RESULT`：PASS→审查通过、POLICY_VIOLATION→策略违规。
- 事件来源：`host`（重复标签）改为 **Coding Agent / AES 测试执行器 / 独立审查器**（见第五节）。
- 前端单元测试覆盖这些映射（`web/src/lib/status.test.ts`，15 用例，全部通过）。

英文技术 ID（provider_type、connection_id、event_type 等）仅作为次级信息展示。

## 二、Module Guidance: PASS

新增 `ModuleGuide` 组件（`web/src/components/ui.tsx`），每个菜单页顶部提供简洁中文说明：当前模块解决什么问题 / 什么时候需要配置 / 配置影响哪些流程 / 推荐的新手操作。

已加入：首页（Dashboard）、项目（Projects）、审计（Audits）、任务（Tasks）、Coding Agent 执行器（Hosts）、模型服务（Providers）、执行方案（ExecutionProfiles）、配置中心（Settings）、创建项目（Planning 降级横幅）。

样式：`web/src/index.css` `.module-guide*`。

## 三、Multi Provider Management: PASS

不再限制 Deterministic / OpenAI-Compatible 只能存在一个实例。新增「模型服务连接」概念（`provider_connections` 表，迁移 0019）：

- 每个连接 = 一个接口类型（deterministic / openai-compatible）+ 供应商预设 + 地址 + 模型 + 密钥引用 + 状态 + 启用/禁用 + 是否默认 + 用途（planning/review/coding/any）+ 持久化测试结果。
- 页面支持：查看全部连接、新建、编辑、复制、测试、启用、禁用、删除、设为默认、查看被哪些执行方案引用、Secret 掩码与重新填写、多连接多模型并存、删除前引用检查。
- 「添加模型服务」向导：选择接口类型 → 供应商预设 → 填写地址和密钥 → 获取或填写模型 → 测试连接 → 保存（`Providers.tsx` 五步 wizard）。
- Xiaomi MiMo / DeepSeek 仅作为 OpenAI Compatible 下的兼容预设（预填参数），不是独立 Provider 类型。
- Deterministic 默认隐藏在开发者模式开关之后。

后端 API（`/api/v1/e3/model-services*`）+ 服务层（`OrchestrationService` 连接 CRUD / 引用检查 / 默认 / 测试持久化）。

自动化验证（`tests/integration/test_config_runtime.py`）：
- `test_model_service_connection_multi_instance_crud`：同类型多实例并存、更新、复制、设默认、启用/禁用、删除。
- `test_model_connection_delete_blocked_by_reference`：被执行方案引用时删除 → 409 `CONNECTION_REFERENCED`。
- `test_model_connection_test_persists_result`：测试结果随连接持久保存。

## 四、Provider Profile Editing: PASS

- 连接可编辑（PATCH `/model-services/{id}`），Secret 仅在新密钥提交时替换（掩码引用保留），支持清除。
- 编辑被引用连接时提示影响范围（`Providers.tsx` 编辑对话框显示引用的执行方案）。
- 引用关系持久化在 `execution_profiles.provider_connection_id`；删除前引用检查阻止误删。

## 五、Provider Role Clarity: PASS

三个模型使用角色明确区分并展示：

| 角色 | 说明 | 配置/展示 |
| --- | --- | --- |
| AES 规划模型 | 生成需求、架构、里程碑 | 连接 `purpose=planning/any`；`planning_model_status` 诊断 |
| AES 审查模型 | 辅助独立 Review | 当前 AES 审查基于 Diff+测试证据，不调模型（角色位预留，`role.review` 配置项） |
| Coding Agent 模型 | 由 Host 使用 | 执行方案选择「Host 自行管理」时明确显示「模型由 Coding Agent 执行器管理」 |

三种 Provider 控制模式（`ProviderControlMode`）分别展示：
- AES_MANAGED →「AES 指定模型服务」：AES 从连接解析地址/模型/密钥注入执行器。
- HOST_MANAGED →「Host 自行管理模型」：模型由 Coding Agent 执行器管理。
- HOST_FIXED →「Host 固定模型」：AES 无法修改。

不适用的 Provider 字段标记隐藏/禁用（`effective_model_source.applies_fields`），不得让用户误以为始终生效。

运行时语义化（`_resolve_provider_details`）：HOST_MANAGED / HOST_FIXED 不再注入模型配置，仅 AES_MANAGED 解析并注入；执行方案引脚连接优先，legacy 单例配置作为回退。

验证：`test_execution_profile_pins_connection_and_effective_source`、`test_execution_profile_host_managed_mode`。

## 六、Execution Profile Clarity: PASS

每个执行方案显示「最终生效配置预览」（`effective_model_source` 端点 + `ExecutionProfiles.tsx` 预览面板）：

```text
执行器 / 模型来源 / 模型服务 / 连接配置 / 模型名称 / 服务地址 / 密钥(掩码)
权限范围(生效字段) / 预算 / 超额许可 / 审查方式
```

创建表单支持选择模型服务连接（→ AES_MANAGED）、覆盖模型、设置预算；控制模式中文标签 + 说明在卡片与预览中呈现。

## 七、Planning Model Diagnosis: PASS

- 自然语言创建项目前检查 AES 规划模型可用性（`GET /api/v1/e3/planning-model/status`）。
- 不可用时**绝不静默使用模板**：`ProjectCreate.tsx` 显示「当前未配置可用的 AES 规划模型。这不代表 Coding Agent 无法使用模型。你可以：1. 前往模型服务配置并测试；2. 明确选择使用内置模板；3. 取消生成。」+ 具体原因 + 未就绪连接 + 「立即配置」入口。
- 使用模板必须用户明确确认（模板确认对话框），并在方案中持续标记生成来源（`source=template` + reason）。
- Deterministic 离线 Provider 不计为可用规划模型（非真实 LLM）。
- 后端 `generate_architecture` 降级原因带上 `planning_diagnosis` 明细。

验证：`test_planning_model_status_deterministic_not_counted`、`test_project_generate_degrades_with_reason`。

## 八、Packaged Pytest Execution: PASS

**根因**：`python -m pytest tests -q` 被改写成 `[sys.executable, "-m", "pytest", ...]`；打包态 `sys.executable` 是 `aes-lab-launcher.exe`，其 argparse 收到 `-m` → exit 2。

**修复**（`packages/aes-api/src/aes_api/e3/runtime.py`）——通用项目运行时解析：

```text
项目指定解释器(.aes/project.json runtime.python)
→ 项目 .venv/Scripts/python.exe
→ 配置的 Python Runtime(product setting python.runtime)
→ py/python PATH 探测
→ 无可用解释器时给出可操作错误
```

- `_run_tests` 与 `CommandAgentHost` 不再把 `sys.executable` 当 Python 解释器；冻结（frozen）态**永不使用产品 exe**。
- 测试前展示并保存：原始测试命令 / 最终解析命令 / Python 路径 / 工作目录 / 环境来源（`resolved_command`、`python_path`、`env_source`，迁移 0019 新增列）。`TaskDetail.tsx` 逐项展示。
- 事件来源重复的 `host` 标签改为可理解的 **Coding Agent / AES 测试执行器 / 独立审查器**（`_EventSink` 按类别派生 source）。

验证：
- `tests/unit/test_runtime_resolution.py`（7 用例）：解析顺序、`test_frozen_never_uses_product_exe`（冻结态绝不返回产品 exe）、无解释器时给出可操作错误。
- `test_run_records_runtime_resolution_and_event_sources`：真实 run 记录解析证据（python_path/env_source/resolved_command），事件来源无 `host`。
- `test_events_carry_review_source`：`review_completed→aes-reviewer`、`tests_completed→aes-test-executor`。

## 九、Demo Repair Workflow: PASS

示例项目在受控任务中真实执行 `pytest tests -q` 并记录 AES 独立执行证据（命令/退出码/解析后命令/Python 路径/来源/工作目录/tree/snapshot）。开发态解析到 AES 后端解释器（configured），打包态解析到项目 .venv 或配置的 Runtime（见第八节验证）。

## 十、Bulk Review Approval: PASS

审查页新增批量操作（`Review.tsx` 工具栏）：

```text
全部批准 / 全部拒绝 / 按筛选结果批量批准
```

- 支持按严重级别、类别筛选后批量；二次确认并展示影响范围（影响 N 个发现项，只记录决策、不改代码、不启动 Agent）。
- 后端 `POST /audits/{audit_id}/review/batch`（`apply_review_batch`）：按 finding_ids 或 filter 逐条幂等 upsert。

验证：`test_review_batch_actions`（按 severity 筛选批量批准、显式 ids、PASS 项永不处理）。

## 十一、Approved Findings To Task: PASS

- 「从已批准问题创建修复任务」自动生成完整任务草案（`POST /audits/{id}/fix-task-draft`）：任务目标、Findings 引用、问题证据、建议修改文件范围、验收标准、测试命令、优先级、执行方案、预算与权限。
- 用户先预览和调整再批准创建（`Review.tsx` 草案预览对话框），**不得直接启动 Agent**。
- 幂等：`findings.task_id` 关联（迁移 0019），同一 Finding 不重复生成多个任务；已生成任务的问题显示关联任务与状态。
- 创建任务后仍需「生成计划 → 批准 → 执行」。

验证：`test_fix_task_draft_and_idempotent_create`（草案字段、创建后 findings 关联、二次创建幂等返回同一任务）。

## 十二、Installer/Portable: PASS

- 重新构建 standalone bundle（PyInstaller 6.21.0，含本次全部修复与重新构建的 web/dist），生成 portable zip；Commit/Tree 与分支 HEAD 一致。
- 打包产物实际启动验证：`aes.exe system health`（冻结运行时，全新数据目录）返回 OK，完整执行迁移链 0001→0019（含新的 provider_connections / 0019 列）——冻结运行时不因本次 schema 变更而失败。
- 打包态测试执行修复由第八节 runtime resolver 单元测试证明（frozen 态永不把产品 exe 当 Python）。
- 产物：
  - `dist/standalone/AES-Lab-1.0.0-win-x64/`（standalone bundle）
  - `dist/AES-Lab-1.0.0-rc.4-E4-win-x64-portable.zip`（189,812,664 bytes）
  - standalone manifest（`--commit <HEAD>`，见发布目录）
- Installer（ISCC）由 CI `experience-build-windows` 在 GitHub 环境构建；本地已产出 portable 并验证冻结运行时启动与迁移。

## 十三、Regression: PASS

- 后端：`tests/integration/test_config_runtime.py`（11 用例，新增）+ `tests/unit/test_runtime_resolution.py`（7 用例，新增）+ 既有 e3/governance/reliable-delivery/usability/e2/migrations/onboarding 等 111 用例 + acceptance/contract（S13 acceptance、e3 契约、doc-links、architecture）全部通过。
- 前端：`tsc --noEmit` + lint（无远程 URL / 无危险 HTML / 无内联脚本）+ vitest（17 用例）全部通过；`vite build` 成功。
- 六项 aes-dev validator 与 Secret / 绝对路径 / 品牌耦合扫描另见发布检查。

## 禁止项复核

- 未新增普通 UI 页面之外的宿主/供应商分支（Deterministic/OpenAI-Compatible 仅数据预设，无品牌分支）。
- 未使用 Fixture 冒充真实 Agent（修复轮证据来自真实命令执行）。
- 未用 compileall 作为功能完成证据（任务测试命令为功能 pytest，AES 独立执行）。
- 未删除或跳过失败测试（弱化检测护栏沿用）。
- 未自动 Commit / Push / Tag / 发布 Stable；未修改验收标准迎合结果。
- 预算合规：所有自动化测试离线执行（Fixture/Deterministic），未发起付费模型调用。
