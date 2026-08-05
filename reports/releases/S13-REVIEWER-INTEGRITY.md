# S13 Reviewer 完整性（独立证据审查）

- 日期：2026-08-05
- 身份：`aes-reviewer`（独立于执行 Coding Agent 的治理组件）

## 完整性要求（第四阶段）与实现

| 要求 | 实现 | 自动化验证 |
| --- | --- | --- |
| 不采用 Coding Agent 的完成声明 | Reviewer 只读 Diff / AES 测试执行记录 / 文件清单 / 工作区快照；从不读取 `result.message` 或 Agent 自述 | `test_reviewer_isolation_ignores_agent_self_report`：Agent 声称完成但 AES 观测到 exit 1 → Review FAIL |
| 每条验收标准输出 PASS/FAIL/NO_EVIDENCE | `verdict` 字段；NO_EVIDENCE 计入 `failed` 并触发 `无缺失证据` 护栏 FAIL | `test_reviewer_no_evidence_blocks_completion` |
| `NO_EVIDENCE` 必须阻止完成 | 任一验收项 NO_EVIDENCE → status FAIL → 不进入 WAITING_APPROVAL | `test_no_evidence_and_weakening_repair_loop`（Round 1 缺产物） |
| 测试失败时不得 Review PASS | 测试退出码非 0 → `测试命令真实退出码为 0` 护栏 FAIL + 相关验收项 FAIL | `test_evidence_bound_pytest_failure_triggers_repair_round`（Round 1） |
| 发现测试被删除、跳过或弱化时必须失败 | Diff 净变化会计：删除测试函数/断言多于新增、新增 `@pytest.mark.skip`、删除测试文件 → 护栏 FAIL | `test_reviewer_test_weakening_detected`、`test_no_evidence_and_weakening_repair_loop`（Round 2） |
| 角色/上下文/结果来源隔离 | `ReviewerService` 独立组件；证据全部由 AES 执行器产生；审查身份写入每条 check | `review.checks[*].reviewer == "aes-reviewer"` |

## 额外完整性检查（可靠交付）

- **无明文 Secret**：源码扫描 `SECRET_KEY/JWT_SECRET/API_KEY/password` 等赋值；
  占位值（`change-me`、`your-secret` 等）不误报；测试夹具（dummy 密码）豁免。
  → `test_reviewer_plaintext_secret_detected`
- **项目目录外无修改**：AES 边界扫描检测父目录新增顶层条目 + 策略引擎文件范围监控。
  → `test_reviewer_boundary_scan_blocks_completion`
- **命令证据绑定**：`docker compose config` 等验收证据命令由 AES 独立执行并记录结果；
  缺失证据命令 → NO_EVIDENCE。→ `test_reviewer_evidence_command_bound`

## 证据链（每次审查持久化）

```text
ReviewerService.review
  ├─ criteria: [{criterion, verdict, passed, evidence, reviewer: aes-reviewer}]
  ├─ guardrails: 测试退出码 / 无越界 / 存在变更 / 未弱化 / 无缺失证据 / 目录边界
  ├─ failed: [...]
  └─ basis: "独立证据审查：Diff + AES 独立测试执行 + 文件清单 + 工作区快照"
```

真实黄金路径的独立审查结果（Round 通过/失败、逐项证据）待执行后回填。
