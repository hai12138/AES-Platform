# S13 Agent Governance — 监督循环结果

- 日期：2026-08-05
- 真实执行：Claude Code 创建 FastAPI 认证项目（黄金路径）

## 监督循环：状态机与自动纠偏

真实黄金路径的监督循环运行结果（完整闭环）：

```text
DRAFT → PLAN_REVIEW_REQUIRED → READY（计划批准）
  → RUNNING（Round 1）
  → BUDGET_EXHAUSTED（Round 1 命中 20 请求预算）   ← 纠偏信号
  → NEEDS_REPAIR（瞬时） → RUNNING（Round 2 自动生成，带预算证据）
  → WAITING_APPROVAL（Round 2 测试 exit 0 + 独立 Review PASS）
  → COMPLETED（用户最终批准）
```

## 状态判定职责（AES，非 Coding Agent 自决）

| 阶段 | 判定者 | 证据 |
| --- | --- | --- |
| 架构已批准 | AES（approve_plan） | 计划 APPROVED 才允许 start_run |
| 预算强制 | AES（监控线程） | Round 1 → `BUDGET_EXHAUSTED`，20/20 请求 |
| 自动纠偏 | AES（监督循环） | Round 1 未完成 → 自动生成 Round 2（继续完成） |
| 客观测试 | AES（_run_tests） | `python -m compileall -q src tests` exit 0 |
| 独立审查 | AES（ReviewerService） | Round 2 → 10/10 检查 PASS |
| 完成判定 | AES（全部条件满足） | 仅 WAITING_APPROVAL（等待用户） |
| 最终批准 | 用户 | APPROVED → COMPLETED |

## 预算与轮次

```yaml
max_rounds: 3
每轮模型请求上限: 20
实际使用: Round1=20, Round2=15（合计 35，未超总上限 60）
allow_paid_overage: false
预算耗尽行为: 暂停 → 自动生成继续轮（在 max_rounds 内）→ 全部轮次耗尽则 NEEDS_REPAIR 请求用户
```

## 纠偏证据（Round 2 payload）

Round 2 运行携带 Round 1 的失败证据（`repair_evidence`）：
预算耗尽（BUDGET_EXHAUSTED）、已创建文件清单；修复目标明确「基于当前目录状态继续完成，
不重新创建已存在的文件，直至满足全部验收标准」。

## 12 项治理能力验证状态

见 `S13-EVIDENCE-MATRIX.md`（全部 ✅，自动化测试 + 黄金路径双重验证）。

## 事件证据

监督循环产生并持久化全部事件（run_started / round_started / host_started /
budget_reached / diff_generated / tests_completed / review_completed），
用户在任务详情可查看事件、Diff、测试、Review、纠偏与预算证据（治理能力 #12）。
