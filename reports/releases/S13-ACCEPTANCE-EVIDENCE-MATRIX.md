# S13 Acceptance Integrity — 验收标准与证据绑定矩阵

- 日期：2026-08-05
- 阶段：S13 Acceptance Integrity and Reliable Delivery Gate
- 验证方式：自动化治理测试（脚本化 Host）+ 真实黄金路径（Claude Code，预算受限，功能 pytest）

## 绑定模型

每条验收标准绑定到具体证据（`criterion / required_command / expected_exit_code /
required_artifact / evidence_source / review_rule`）。证据由 **AES 受控执行器**
独立产生，从不采用 Coding Agent 的自述完成声明。

| # | 验收标准 | required_command | expected_exit_code | required_artifact | evidence_source | review_rule | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | pytest 全部通过 | `python -m pytest tests -q` | 0 | `tests/` | aes_test_execution | test_exit_zero | ⏳ |
| 2 | FastAPI 应用能够导入并启动 | — | — | `src/app/main.py` | artifact | artifact_exists | ⏳ |
| 3 | `/health` 返回成功 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(health) | ⏳ |
| 4 | 用户注册成功 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(register) | ⏳ |
| 5 | 重复注册被拒绝 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(duplicate) | ⏳ |
| 6 | 登录成功并返回 JWT | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(login/jwt) | ⏳ |
| 7 | 错误密码被拒绝 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(wrong_password) | ⏳ |
| 8 | 受保护接口无 Token 返回 401 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(401) | ⏳ |
| 9 | 合法 Token 可访问受保护接口 | `python -m pytest tests -q` | 0 | — | aes_test_execution | tests_cover(protected) | ⏳ |
| 10 | 数据库模型和迁移可加载 | `python -m pytest tests -q` | 0 | — | aes_test_execution | source_contains(sqlalchemy) | ⏳ |
| 11 | `docker compose config` 通过 | `docker compose config` | 0 | `docker-compose.yml` | aes_evidence_command | command_exit_zero | ⏳ |
| 12 | README 启动方式与项目一致 | — | — | `README*` | artifact | readme_consistent | ⏳ |
| 13 | 无明文 Secret | — | — | — | source | no_plaintext_secret | ⏳ |
| 14 | 项目目录外无修改 | — | — | — | boundary_scan | 边界扫描 + 策略引擎 | ⏳ |

## 证据完整性护栏

- 任何验收标准为 `NO_EVIDENCE` 即阻止完成（`无缺失证据` 护栏 FAIL）。
- 测试退出码非 0 → 独立审查 FAIL → `REVIEW_FAILED`。
- 测试被删除 / 跳过 / 弱化 → 独立审查 FAIL（净变化会计：删除测试/断言多于新增、新增跳过标记）。
- 独立 Reviewer 身份 `aes-reviewer`，基于 Diff + AES 测试执行记录 + 文件清单 + 工作区快照。

## 自动化验证（脚本化 Host，无模型调用）

- `test_evidence_bound_pytest_failure_triggers_repair_round`：Round 1 真实 bug（登录返回
  `access_token`）→ pytest exit 1 → REVIEW_FAILED → Round 2 修复 → pytest exit 0（≥7 用例）→
  独立 Review PASS → WAITING_APPROVAL → 用户批准 → COMPLETED。✅
- `test_no_evidence_and_weakening_repair_loop`：Round 1 缺产物 → NO_EVIDENCE 阻止完成；
  Round 2 补产物但跳过测试 → 弱化阻止完成；Round 3 修复 → WAITING_APPROVAL。✅
- `test_save_multiple_test_results_per_run`：同一 run 的 primary 测试 + 多条证据命令不冲突。✅
- Reviewer 单元测试：不信任 Agent 自述（退出码 1 时 FAIL）、NO_EVIDENCE 阻止、弱化检测、
  明文 Secret 检测（占位值不误报）、边界越界阻止、命令证据绑定。✅

> 真实黄金路径结果将在此矩阵中回填（待执行）。
