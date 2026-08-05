# S13 Final Human Acceptance and Defect Closure

- 日期：2026-08-05
- 验收制品：AES E4 Experience Artifact（冻结运行时，真实用户路径驱动）
- 方式：真实浏览器（msedge + Playwright）点击 + 真实 HTTP 操作，针对冻结制品的打包后端（非开发 harness）
- 范围：不新增功能、不进入 S14、不发布 Stable

## 验收制品对齐

```yaml
branch:         experience/v1.0.0-rc.4
commit:         9ad85d0db59f25d807863395c9949b3c8d2c6d64
tree:           e0834baa081885bd4c6f594ad83ccb98c950d613
artifact_commit: 9ad85d0db59f25d807863395c9949b3c8d2c6d64   # release-manifest.json
artifact_tree:  e0834baa081885bd4c6f594ad83ccb98c950d613   # bundle 由与 HEAD 一致的干净工作树构建
installer:      dist/AES-Lab-1.0.0-rc.4-E4-win-x64-setup.exe   (95,738,722 B)
portable:       dist/AES-Lab-1.0.0-rc.4-E4-win-x64-portable.zip (189,812,664 B)
```

Commit 与 Tree 均与分支 HEAD 一致，无需重建。

## 验收结果

```text
S13 FINAL HUMAN ACCEPTANCE

Artifact Alignment: PASS
Provider Management: PASS
Provider Editing: PASS
Model Role Clarity: PASS
Planning Model: PASS
No Silent Template Fallback: PASS
Packaged Pytest: PASS
Demo Governance Loop: PASS
Bulk Review Workflow: PASS
Finding To Task: PASS
Natural Language Project Flow: PASS
Restart Persistence: PASS

Real User Issues Found: 0
Fixed: 0（仅验收 harness 自身问题，非产品缺陷）
Remaining: 0

S13 Human Acceptance: PASS
Ready for S14: YES
Stable: PAUSED
```

---

## 路径一：模型服务 — PASS

真实操作（打包后端 HTTP + 浏览器）：
创建两个 OpenAI-Compatible 连接（不同模型）→ 测试 → 保存 → 列表 → 编辑 → 复制 → 禁用 → 重新启用。

证据（`.acceptance-e4/evidence.json` path1）：

| 项 | 结果 |
| --- | --- |
| created_connections（两个连接） | ✅ 验收连接一 / 验收连接二 |
| different_models | ✅ acceptance-model-a ≠ acceptance-model-b |
| test_results（本地 mock，离线） | ✅ [true, true] |
| test_persisted | ✅ 测试结果随连接持久保存 |
| list_contains_both | ✅ |
| secret_masked_in_list | ✅ 全部为 session:/env: 引用 |
| edit_kept_secret_ref | ✅ 编辑不覆盖掩码（未重填密钥，引用保留） |
| edit_applied | ✅ 改名 + 改模型生效 |
| copy_created | ✅ 生成「（副本）」 |
| disable_enable | ✅ 禁用→重新启用 |
| reference_visible | ✅ 能查看被哪些执行方案引用 |
| single_default / default_is_c1 | ✅ 默认唯一且正确 |

浏览器检查（browser_ui_checks）：
- `deterministic_hidden_non_dev` ✅ Deterministic 仅在开发者模式显示
- `deterministic_shown_in_dev` ✅ 开发者模式显示
- `presets_are_compatible` ✅ Xiaomi MiMo 等作为「供应商预设（不是独立 Provider 类型）」
- `secret_masked_in_ui` / `no_plaintext_key_visible` ✅ 界面无明文密钥

重启后配置保留见路径七。

## 路径二：模型角色 — PASS

- 界面明确区分三角色：`role.planning` AES 规划模型 / `role.review` AES 审查模型 / `role.coding` Coding Agent 模型（配置中心目录项 + 连接用途字段）。
- 执行方案显示三种控制模式：AES 指定模型服务（AES_MANAGED）/ Host 自行管理模型（模型由 Coding Agent 执行器管理）/ Host 固定模型。
- 任务详情展示最终生效的执行器（host_type）、模型控制方式（provider_control_mode 中文标签）、连接配置（connection_name）与模型名称（requested_model → reported_model）。

证据（API path2 + 浏览器）：`roles_in_catalog` 三项齐全、`group_zh_names`（Coding Agent 执行器/模型服务/执行方案）、`host_managed_source`="Coding Agent 执行器管理"、`aes_managed_source`="AES 指定模型服务"、`aes_managed_connection`/`aes_managed_model`；浏览器 `role_clarity`/`execution_profile_modes`/`task_detail_effective_source`/`task_detail_control_mode` 全 ✅。

## 路径三：架构生成 + 无静默模板 — PASS

配置可用规划模型后生成：`source="model"`、`provider_type="openai-compatible"`、`connection_id` 记录、reason="已由配置的模型服务生成。" ✅

禁用全部规划可用连接后再次生成：
- `planning_unavailable` ✅
- `template_source="template"`，reason 明确「未配置可用的 AES 规划模型……你可以：1. 前往模型服务配置并测试；2. 明确选择使用内置模板；3. 取消生成。」✅
- `planning_diagnosis_carried` ✅ 降级原因带回诊断

浏览器（规划不可用时）：`planning_gate_banner` ✅ 明确提示不可用 + `planning_gate_confirm_dialog` ✅ 弹「我明确选择使用内置模板」确认 + `no_silent_template_generated` ✅ 取消确认后未生成（无静默模板）。

## 路径四：示例项目修复 — PASS

创建示例副本 → Audit（2 个需处理发现项）→ 批量批准 → 生成修复任务 → Coding Agent（命令执行器）修改 → AES 独立运行 pytest → 独立 Review → 用户批准 → COMPLETED。

关键打包证据（frozen 制品，真实 Python Runtime，绝未使用产品 EXE）：

```yaml
run_status: COMPLETED
original_command: pytest tests -q
resolved_command: D:\miniconda3\python.EXE -m pytest tests -q
python_path: D:\miniconda3\python.EXE
env_source: path-probe
exit_code: 0
working_directory: ...\e3-tasks\TASK-...
python_not_product_exe: true
review_status: PASS
review_checks: 6
event_sources: [aes, aes-reviewer, aes-test-executor, coding-agent]
task_after_approval: COMPLETED
```

- 测试命令由真实 Python（miniconda，PATH 探测）执行，`python_not_product_exe=true`。
- 持久化证据齐全：原始命令 / 解析命令 / Python 路径 / 工作目录 / Runtime 来源 / exit code / stdout/stderr（`task_test_results` 0019 列）。
- 事件来源区分 Coding Agent / AES 测试执行器 / 独立审查器。

## 路径五：Review 批量闭环 — PASS

- 批量拒绝 2 项 ✅、按严重级别筛选批量批准（HIGH→1 项）✅、`pending_after_filter=0` ✅。
- 从已批准问题生成任务草案：draft 自动包含 Findings 引用（含 evidence 字段）、文件范围、验收标准、测试命令、执行方案、预算、优先级 ✅。
- 幂等：同一 Finding 两次创建 → 同一任务（`idempotent_same_task=true`，`first_task=TASK-...`）✅ 不重复创建。

## 路径六：自然语言创建项目 — PASS

描述需求 → 生成架构（`source=model`，真实规划连接）→ 修改重新生成 → 批准 → 创建受控任务 → Coding Agent 创建业务代码。

- `pre_approval_target_absent` ✅ 批准前不写任何文件
- `control_metadata_exists` + `business_files_after_create=[]` → `aes_only_writes_control` ✅ AES 只创建 .aes 控制元数据
- 任务运行后 `business_files_after_run=["src","tests"]` → `agent_created_business_code=true` ✅ 业务文件由 Coding Agent 创建
- `nl_run_status=COMPLETED` ✅ 受控任务完成（compileall + 独立 Review 通过）

## 路径七：重启持久化 — PASS

关闭 AES 与后台进程后重启（同一数据目录），逐项比对重启前后状态指纹（`state-before-restart.json` vs 重启后实时状态）：

```yaml
connections_preserved: true
connection_details_preserved: true   # 名称/模型/启用/默认/用途/Secret 掩码
profiles_preserved: true
profile_references_preserved: true   # 连接引用
projects_preserved: true
tasks_preserved: true
test_evidence_review_preserved: true  # 测试证据 + Review 结论
finding_task_links_preserved: true    # Finding ↔ 修复任务关联
```

全部正确恢复。

## 缺陷处理

验收过程中未复现产品缺陷。期间修正的问题均为**验收 harness 自身**问题，记录如下（不影响制品）：

| # | 问题 | 根因 | 处理 |
| --- | --- | --- | --- |
| 1 | 验收客户端请求路径缺 `/api/v1` 前缀 | harness client 拼 URL 错误 | 修复 `s13_acceptance_client._request` |
| 2 | 架构生成未走模型（返回 template） | mock 服务器在路径一后 shutdown | mock 生命周期移至整个验收运行期 |
| 3 | NL 项目 Review 失败 | mock 架构声明 `src/app/main.py`，而捆绑 demo agent 只产出 `src/aes_demo/client.py`（评审「入口/main」启发式不匹配） | mock 架构（测试替身）与 demo agent 实际输出对齐 |
| 4 | 重启比对误报 | 重启后 `get_task` 只返回运行摘要（无测试证据），且 finding 字典多一个 `status` 键 | 重启验证改取完整 run 明细并归一化比较 |

以上均不改动产品验收标准；`mock` 为离线规划模型测试替身，`generic_agent` 为捆绑演示 Coding Agent。

## 验收环境与合规

- 验收对象：冻结 `aes-lab.exe` 打包后端（E4 standalone bundle，端口 8444）+ 打包 web 资产；真实 msedge 浏览器 + Playwright 点击；真实 HTTP（session bootstrap + CSRF）。
- 示例项目修复与 NL 项目的 Coding Agent = 捆绑 `generic_agent.py`（命令执行器），在其解析出的真实 Python 下运行。
- 未新增功能、未进入 S14、未发布 Stable、未创建 Tag、未合并 main（分支 HEAD 9ad85d0）。
- 模型连接测试与架构生成均指向本地 mock（离线），无付费模型调用。
