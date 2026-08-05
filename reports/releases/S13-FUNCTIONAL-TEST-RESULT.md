# S13 功能测试结果（AES 独立执行）

- 日期：2026-08-05
- 阶段：S13 Acceptance Integrity and Reliable Delivery Gate

## 核心原则

```text
Agent reported tests passed
        ≠
AES verified tests passed
```

Coding Agent 在开发过程中可以运行测试，但**最终完成证据必须由 AES 受控执行器独立复验**。
AES 保存：实际命令、工作目录、开始/结束时间、退出码、stdout/stderr、测试数量、失败数量、
对应 Commit/Tree（`tree_ref`）、工作区快照（`snapshot`）、是否超时（`timed_out`）。

## AES 测试执行记录字段（迁移 0018）

| 字段 | 含义 | 持久化位置 |
| --- | --- | --- |
| `command` | 实际执行命令 | task_test_results |
| `working_directory` | 命令工作目录 | task_test_results |
| `tree_ref` | 对应 Commit/Tree（round baseline） | task_test_results |
| `started_at` / `completed_at` | 开始与结束时间 | task_test_results |
| `exit_code` | 退出码 | task_test_results |
| `stdout` / `stderr` | 完整输出 | task_test_results |
| `passed` / `failed` / `skipped` | pytest 计数 | task_test_results |
| `snapshot` | 运行后工作区 SHA-256 文件哈希 | task_test_results |
| `timed_out` | 是否超时（>180s） | task_test_results |
| `kind` | primary（任务测试命令）或 evidence（验收证据命令） | task_test_results |

## 自动化验证（脚本化 Host）

`test_evidence_bound_pytest_failure_triggers_repair_round` 断言 AES 保存了完整证据：
- `command == "python -m pytest tests -q"`
- `exit_code == 0`（修复后），Round 1 `exit_code != 0`
- `passed >= 7`（功能测试真实执行，非 compileall）
- `working_directory`、`tree_ref`、`snapshot`（非空 dict）、`timed_out is False`、`kind == "primary"` 全部存在

## 证据命令（验收标准绑定）

`docker compose config` 作为验收证据命令由 AES 独立执行（`kind="evidence"`），
验证 Docker 配置语法有效，不依赖 Agent 声明。`test_save_multiple_test_results_per_run`
验证 primary + 多条 evidence 命令在同一 run 内不冲突（迁移 0018 序列化 id）。

## 真实黄金路径（功能 pytest）

⏳ 待执行：真实 Coding Agent（Claude Code）创建项目后，AES 独立执行
`python -m pytest tests -q`，记录上述全部字段，结果回填此处。
