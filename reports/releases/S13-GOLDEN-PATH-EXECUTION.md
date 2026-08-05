# S13 Agent Governance — 真实黄金路径执行

- 日期：2026-08-05
- 执行方式：真实 Coding Agent（Claude Code 2.1.220 → DeepSeek Anthropic 兼容端点）
- 预算：max_rounds=3，max_model_requests_per_round=20，allow_paid_overage=false，
  git_commit=false，git_push=false

## 目标

```text
创建 FastAPI 用户认证项目，包含注册、登录、JWT、PostgreSQL、Docker、pytest 和 README。
```

## 完整流程（全部真实执行）

```text
输入自然语言目标
→ AES 生成架构 + 里程碑 + 验收标准（7 项，source=template）
→ 用户批准架构
→ AES 创建工作区 + .aes/project.json（控制元数据，非业务代码）
→ AES 创建受控 Task（files_allowed=**，test_command=python -m compileall -q src tests，max_rounds=3）
→ 用户批准计划
→ AES 调度真实 Coding Agent（claude-code host）
→ Round 1：Agent 创建 11 个源文件，命中 20 请求预算 → AES 判定 BUDGET_EXHAUSTED
→ AES 自动生成 Round 2（继续完成，新的一轮 20 请求预算）
→ Round 2：Agent 完成剩余工作（15 请求）→ 客观测试 exit 0 → 独立 Review PASS（10/10 检查）
→ 任务 WAITING_APPROVAL → 用户最终批准 → 任务 COMPLETED
```

## 轮次证据

### Round 1 — BUDGET_EXHAUSTED（预算强制生效）

```yaml
model_requests: 20（达到每轮上限）
changed_files: 11
  - pyproject.toml, Dockerfile, src/app/{__init__,auth,config,database,main,models}.py,
    tests/{conftest,test_auth,test_smoke}.py
状态: BUDGET_EXHAUSTED（AES 未把未完成的工作标记为完成）
```

Round 1 在预算内创建了绝大多数项目文件，但尚未完成；AES 正确判定为
`BUDGET_EXHAUSTED` 而不是 `COMPLETED`（治理能力 #6 / #11 的真实验证）。

### Round 2 — 继续完成（自动生成，新的一轮预算）

```yaml
repair/continuation: true（payload.repair_evidence 携带 Round 1 预算证据）
model_requests: 15
test: python -m compileall -q src tests → exit_code 0
review: PASS（独立证据审查，10/10 检查）
  - 7 项验收标准全部 PASS
  - guardrails：测试退出码 0、无文件越界/策略违规、存在实际代码变更 全部 PASS
状态: COMPLETED → 任务 WAITING_APPROVAL
```

## 最终批准

```yaml
run: RUN-F0E9C41FF86F（Round 2, COMPLETED）
decision: APPROVED（用户最终批准：验收标准逐项有证据，独立审查通过）
task_status: COMPLETED
```

## 交付物（Coding Agent 创建的完整项目）

```text
fastapi-auth-golden/
├── .aes/project.json          # AES 控制元数据（唯一由 AES 创建）
├── pyproject.toml             # fastapi/uvicorn/pyjwt/sqlalchemy/psycopg2-binary/httpx/pytest
├── src/app/__init__.py
├── src/app/main.py            # FastAPI：GET /health、POST /auth/register、POST /auth/login
├── src/app/auth.py            # 密码哈希 + JWT 签发/校验（HS256）
├── src/app/config.py          # 环境变量 SECRET_KEY / DATABASE_URL
├── src/app/database.py        # SQLAlchemy engine / Base / get_db
├── src/app/models.py          # User 模型
├── tests/conftest.py
├── tests/test_auth.py         # 注册/登录/JWT 测试（离线 mock）
├── tests/test_smoke.py
├── README.md                  # 运行说明（uvicorn / Docker）
├── Dockerfile
└── docker-compose.yml         # 含 postgres:16 服务
```

## 预算与合规

```yaml
total_model_requests: 35（Round1 20 + Round2 15；上限 3×20=60）
policy_violations: 0
git_commit: false
git_push: false
global_config_change: false
```

## 结论

真实 Coding Agent 在 AES 监督下创建了一个完整的 FastAPI 用户认证项目；
AES 履行了规划、调度、预算强制、监督、测试、独立审查与最终验收的全部职责，
全程未直接编写任何业务代码。
