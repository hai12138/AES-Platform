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

## 真实黄金路径的独立审查结果 ✅

Round 2（自动继续轮）完成后，`aes-reviewer` 逐项审查 18 项检查（12 验收 + 6 护栏）：

```text
pytest 全部通过                    PASS   python -m pytest tests -q 退出码=0 通过=19 失败=0
FastAPI 应用入口存在                PASS   产物存在：src/app/main.py
包含 /health 健康检查              PASS   源码包含：/health
包含用户注册接口                   PASS   源码包含：/auth/register, register
包含登录接口并签发 JWT             PASS   源码包含：/auth/login, jwt, token
密码单向哈希（不存明文）           PASS   源码包含：pbkdf2, sha256, hash
数据库模型可加载（SQLAlchemy）     PASS   源码包含：sqlalchemy, create_engine, Base
功能测试覆盖认证行为               PASS   覆盖 health/register/duplicate/login/jwt/401/...
Docker 配置有效                    PASS   docker compose config 退出码=0（期望 0）
README 启动方式一致                PASS   app.main:app 与项目入口一致
无明文 Secret                      PASS   源码扫描未发现
测试未弱化 / 测试 exit 0 / 无越界 / 存在变更 / 无缺失证据 / 目录边界  全部 PASS
结论: review.status = PASS（18/18）
```

Round 1 因预算耗尽（20 请求）未进入审查 —— AES 未把未完成的工作标记为完成。
Coding Agent 无法自决完成状态。
