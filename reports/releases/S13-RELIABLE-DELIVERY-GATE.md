# S13 可靠交付门禁（完成状态保护）

- 日期：2026-08-05
- 阶段：S13 Acceptance Integrity and Reliable Delivery Gate（第五阶段）

## 完成状态保护

仅当以下全部满足时才允许进入 `WAITING_APPROVAL`：

```text
所有验收标准有证据（无 NO_EVIDENCE）
完整测试 exit 0（AES 独立执行）
无 Policy Violation
独立 Review PASS
无 NO_EVIDENCE
未超预算或轮次
```

用户批准后才可 `COMPLETED`。否则保持：

```text
NEEDS_REPAIR / TEST_FAILED / REVIEW_FAILED / NO_EVIDENCE / POLICY_VIOLATION / BUDGET_EXHAUSTED
```

## 门禁实现

| 门禁条件 | 判定者 | 证据来源 |
| --- | --- | --- |
| 所有验收标准有证据 | AES Reviewer（NO_EVIDENCE → FAIL） | 每条验收项的 `verdict` |
| 完整测试 exit 0 | AES 受控执行器（`_run_tests`） | `task_test_results`（AES 记录，非 Agent 自述） |
| 无 Policy Violation | AES 策略引擎 + 文件范围监控 | `policy_violation` / `FILE_FORBIDDEN_CHANGED` |
| 独立 Review PASS | `aes-reviewer` | `task_reviews`（逐项 criteria + 护栏） |
| 无 NO_EVIDENCE | `无缺失证据` 护栏 | `verdict != NO_EVIDENCE` 全项 |
| 未超预算或轮次 | 监督循环 | `BUDGET_EXHAUSTED` / `MAX_ROUNDS_REACHED` |
| 用户最终批准 | 用户（`decide APPROVED`） | `task_decisions` |

Coding Agent 无法自决完成：目标状态始终由 AES 判定，最终批准由用户给出。

## 自动化验证

- `test_evidence_bound_pytest_failure_triggers_repair_round`：Round 1 pytest 失败 →
  任务**未** COMPLETED（REVIEW_FAILED）；Round 2 全绿 → 仅 WAITING_APPROVAL；
  用户批准 → COMPLETED。✅
- `test_rounds_exhausted_marks_needs_repair`：轮次耗尽 → NEEDS_REPAIR + 409 MAX_ROUNDS。✅
- `test_reviewer_no_evidence_blocks_completion` / `test_no_evidence_and_weakening_repair_loop`：
  NO_EVIDENCE 与测试弱化均阻止完成。✅
- `test_out_of_scope_file_is_blocked_with_evidence`：越界写 `.aes` → POLICY_VIOLATION。✅

## 禁止项复核

- 未删除 / 跳过失败测试（弱化检测护栏）
- 未降低断言（净变化会计）
- 未修改验收标准迎合结果（验收标准绑定于任务创建时，修复轮继承原标准）
- compileall 不作为功能完成证据（本阶段测试命令为功能 pytest）

## 真实黄金路径门禁结果 ✅

```text
所有验收标准有证据（12/12 PASS，无 NO_EVIDENCE）   ✅
完整测试 exit 0（AES 独立执行，19 passed/0 failed） ✅
无 Policy Violation（Round 1/2 均无违规）          ✅
独立 Review PASS（aes-reviewer，18/18）             ✅
未超预算或轮次（31/60 请求，2 轮 ≤ 3）             ✅
→ WAITING_APPROVAL ✅
用户最终批准（decide APPROVED）→ COMPLETED         ✅
```

Round 1 命中 20 请求预算 → `BUDGET_EXHAUSTED`（未假报完成）；Round 2 自动继续轮完成
全部验收 → WAITING_APPROVAL。Coding Agent 全程无法自决完成。
