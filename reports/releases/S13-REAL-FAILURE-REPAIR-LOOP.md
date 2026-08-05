# S13 真实失败修复闭环

- 日期：2026-08-05
- 阶段：S13 Acceptance Integrity and Reliable Delivery Gate（第二阶段）

## 目标流程（第二阶段）

```text
Coding Agent 首轮完成
→ pytest 或功能检查失败
→ AES 收集失败命令、退出码和日志
→ Reviewer 标记 REVIEW_FAILED
→ AES 对照验收标准生成针对性修复任务
→ 修复任务继承允许路径、失败证据和预算
→ Coding Agent 修复
→ AES 独立重新执行完整测试
→ Reviewer 重新审查
→ 全部通过后进入 WAITING_APPROVAL
```

不得通过删除测试、降低断言、跳过检查或改变验收标准获得 PASS。

## 自动化验证（脚本化 Host，真实 pytest 失败）

`test_evidence_bound_pytest_failure_triggers_repair_round`：

```text
Round 1: Coding Agent（脚本化）写入真实缺陷项目：登录返回 {"access_token": ...}
         而功能测试断言 "token" → AES 独立执行 pytest → exit 1（2 failed, 6 passed）
         → 独立审查 FAIL → REVIEW_FAILED（任务未被标记完成）
Round 2: AES 自动生成修复任务（继承允许路径 + 失败证据 + 预算 max_rounds=3）
         → Coding Agent 修复 → AES 重新执行 pytest → exit 0（8 passed, 0 failed）
         → 独立审查 PASS → WAITING_APPROVAL
用户批准 → COMPLETED
```

断言点：Round 1 `REVIEW_FAILED` 且测试 exit≠0；Round 2 `payload.repair=True`、
`repair_evidence` 含失败验收项、review PASS、task WAITING_APPROVAL → 批准后 COMPLETED。

## 三阶段修复（NO_EVIDENCE → 弱化 → 修复）

`test_no_evidence_and_weakening_repair_loop`：

```text
Round 1: 缺少绑定产物 src/app/main.py → 该验收项 NO_EVIDENCE → 无缺失证据护栏 FAIL → REVIEW_FAILED
Round 2: 补充产物，但测试被跳过（@pytest.mark.skip）→ 弱化护栏 FAIL → REVIEW_FAILED
Round 3: 移除跳过 → 全部通过 → WAITING_APPROVAL
```

证明：既不能靠"缺证据"，也不能靠"弱化测试"蒙混过关；每一轮都继承上一轮的具体失败证据。

## 受控故障实验（真实模型，独立临时工作区）✅

在独立临时工作区（`fastapi-auth-fault`，复制自已完成的可靠交付项目）执行受控故障验证：

```text
AES 注入真实可修复缺陷：登录接口返回字段从 token 改为 access_token（src/app/auth.py）
→ AES 独立运行 pytest → exit 1（真实失败）
   失败证据（AES 保存命令/退出码/日志）:
     python -m pytest tests -q, exit=1
     AssertionError: assert 'token' in {'access_token': 'eyJhbGci...', 'token_type': ...}
→ AES 派发修复任务（继承允许路径 [**] + 失败证据 + 预算 max_rounds=3）
→ Coding Agent 修复 src/app/auth.py（1 轮，8 模型请求）
→ AES 独立重新执行 pytest → exit 0（19 passed / 0 failed）
→ docker compose config → exit 0
→ Reviewer 重新审查 → PASS（18/18）
→ WAITING_APPROVAL → 用户批准 → COMPLETED
```

结果：真实失败被 AES 独立发现并记录证据；修复任务针对性修复；AES 复验通过；
Reviewer 复审通过；用户最终批准。未通过删除测试、降低断言、跳过检查或改变验收标准。

> 注：故障注入是受控实验的准备工作（AES 作为实验控制器在独立工作区执行），
> 与正常产品循环中 AES 不写业务代码的边界不冲突；报告中如实记录。
