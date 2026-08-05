# S13 Agent Governance — 职责边界审计

- 日期：2026-08-05
- 分支：experience/v1.0.0-rc.4

## 结论

审计发现 **1 处职责边界违规**并已修复：`project_generator.create_project` 此前
直接在业务后端中生成项目骨架（pyproject.toml / src / tests / Dockerfile 等业务代码）。
AES 必须是规划器、调度器、监督器、纠偏器和验收器，**不得代替 Coding Agent 编写业务代码**。

修复后边界：

```text
AES 生成项目规格 + 里程碑 + 验收标准
→ 用户批准架构
→ AES 创建工作区 + .aes/project.json 控制元数据（非业务代码）
→ AES 创建受控 Task（文件范围 / 命令 / 预算 / 验收）
→ 用户批准计划
→ AES 调度真实 Coding Agent 在批准目录创建全部项目文件
→ AES 监督文件/命令/预算/事件
→ AES 执行客观测试
→ 独立 Reviewer 基于证据审查（不复用 Agent 自述）
→ 未通过则自动生成带证据的下一轮修复任务
→ 测试 + Review 通过 → 用户最终批准 → 完成
```

## 逐项审计结果

| 环节 | 谁负责 | 结论 |
| --- | --- | --- |
| 生成架构（需求/技术栈/模块/API/安全/测试/部署/步骤/风险） | AES（ProjectGeneratorService） | ✅ 架构设计是 AES 职责 |
| 创建目录与业务代码 | Coding Agent | ❌→✅ 修复前 AES 直接写骨架；修复后仅由 Coding Agent 创建 |
| 创建工作区、任务元数据、控制文件 | AES | ✅ 允许（.aes/project.json） |
| 拆解里程碑与验收标准 | AES | ✅ 新增（milestones / acceptance_criteria） |
| 定义文件、命令、预算、验收边界 | AES（计划 + PolicyEngine） | ✅ |
| 调度 Coding Agent | AES（OrchestrationService） | ✅ |
| 监督执行（文件越界/预算/命令） | AES（监控线程 + PolicyEngine） | ✅ |
| 收集证据（Diff/测试/事件） | AES | ✅ |
| 发现偏差、生成下一轮修复任务 | AES（Reviewer 失败 → 自动修复轮） | ✅ 新增 |
| 调度独立 Reviewer | AES（ReviewerService，独立于执行 Agent） | ✅ 新增 |
| 执行客观测试 | AES（`_run_tests`，真实退出码） | ✅ |
| 判断完成 | AES（全部条件满足才 COMPLETED） | ✅ |
| 提交目标 / 批准方案与结果 | 用户 | ✅ |
| 编写与修改代码 / 运行开发命令 / 写测试 | Coding Agent | ✅ |

## 关键检查项

- 存在 AES 直接生成业务代码的模板实现：**是（已移除）**。`_build_scaffold` /
  `_sanitize_name` 等生成器逻辑已删除。
- 存在"只改状态但没有执行闭环"：**否**。任务状态由真实执行轮次驱动；完成状态
  仅在架构批准 + 无违规 + 测试 exit 0 + 独立 Review 通过 + 用户最终批准后置位。
- Reviewer 是否与执行 Agent 独立：**是**。ReviewerService 基于实际 Diff / 测试
  退出码 / 文件证据判断，从不复用执行 Agent 的自述结果。

## 修复清单

```yaml
project_generator.py:
  - generate_architecture 增加 milestones + acceptance_criteria（AES 拆解）
  - create_project 不再写业务代码：仅创建工作区 + .aes/project.json 控制元数据
  - create_project 创建受控 Task（files_allowed=**，test_command 来自架构，acceptance_criteria / max_rounds 持久化）
  - 删除 _build_scaffold / _sanitize_name 等模板生成器
orchestration.py:
  - 计划携带 acceptance_criteria / max_rounds / execution_mode
  - 监督循环：Review 失败 → 自动生成带证据的修复轮，max_rounds 上限
  - 状态机：NEEDS_REPAIR / WAITING_APPROVAL / POLICY_VIOLATION / BUDGET_EXHAUSTED / REVIEW_FAILED
  - 新项目 in_place 执行（Coding Agent 在批准目录创建文件）；git diff 支持未跟踪新文件
e3/reviewer.py:
  - 新增 ReviewerService（独立证据审查，不复用执行 Agent 结果；按验收标准逐项给证据）
storage:
  - 迁移 0017：tasks 增加 acceptance_criteria / max_rounds
```

## 修复结果（已验证）

- `test_boundary_aes_does_not_write_business_code`：create_project 只写 `.aes/project.json`，
  不写 pyproject.toml / src / README；创建受控 Task（files_allowed=**、acceptance_criteria）。
- `test_supervisor_loop_repair_round_and_user_approval`：round1 缺 Dockerfile → REVIEW_FAILED；
  AES 自动生成 round2 修复（payload 携带失败证据）→ 独立审查 PASS → 任务 WAITING_APPROVAL；
  用户 APPROVED 后 → COMPLETED。
- `test_rounds_exhausted_marks_needs_repair`：3 轮均失败 → NEEDS_REPAIR，再次 start 返回 409。
- `test_out_of_scope_file_is_blocked_with_evidence`：越界写 `.aes/project.json` → POLICY_VIOLATION + 证据。
- 全量回归（unit + contract + integration + 浏览器 E2E）：PASS。
