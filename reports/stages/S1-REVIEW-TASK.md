# S1 独立只读审查任务书

执行人：独立只读审查 Agent（s1_review）

## 硬性约束（违反即视为审查失败）

* 禁止修改、创建、删除任何文件（包括本任务书、任何报告）；
* 禁止 `git add` / `git commit` / `git tag` / `git push`；
* 禁止安装、卸载或升级任何软件；
* 审查结论必须以最终回答形式输出，禁止写入文件。

## 仓库与基线

* 仓库根：`D:\product\AES-Platform`
* S0 已验收基线：Commit `c09cd35`、Tag `aes-s0-accepted`（21 个公共 Schema 冻结）
* S1 待审查范围：`packages/aes-core/`、`packages/aes-storage/`、`tests/`（unit/integration/contract/security/cross-platform/acceptance）、
  `reports/stages/S1-PLAN.md`、`docs/development/environment.md`

## 执行步骤

1. `Get-Content -Raw` 读取 `docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（最高基线，重点第 5、15 节与禁止事项第 18 节）。
2. 阅读 `docs/architecture/` 下 SYSTEM-ARCHITECTURE、STORAGE-MODEL、SECURITY-MODEL、TEST-STRATEGY、DOMAIN-MODEL、MILESTONES.md（S1 节）、AGENTS.md。
3. 阅读 `reports/stages/S1-PLAN.md`，核对需求追踪矩阵。
4. 审查 `packages/aes-core/src/aes_core/`：config、errors、logging、events、plugins、providers、paths、fs、versioning。
5. 审查 `packages/aes-storage/src/aes_storage/`：engine、migrate、backup、config_store、models、migrations。
6. 审查 `tests/` 全部测试文件，确认覆盖：单元、集成、契约、失败回滚、路径安全、配置优先级、迁移升级/降级、幂等、跨平台。
7. 确认 S0 冻结的 21 个 Schema 与 `registry/architecture/` 未被修改（与 Commit `c09cd35` 对比）。
8. 运行验收命令（每条先执行 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache';`）并记录退出码：
   - `uv sync`
   - `uv run pytest tests/unit`
   - `uv run pytest tests/integration`
   - `uv run pytest tests/contract`
   - `uv run pytest tests/security`
   - `uv run pytest tests/cross-platform`
   - `uv run pytest tests/acceptance`
   - `uv run aes-dev validate-schemas`
   - `uv run aes-dev validate-doc-links`
   - `uv run aes-dev validate-architecture`
   - `uv run aes-dev validate-milestones`
   - `uv run aes-dev validate-traceability-model`
9. 运行 `git status`，确认工作区无生成物待提交（`.venv/`、`__pycache__/`、`.pytest_cache/`、`*.db` 均被 .gitignore 排除）。

## 审查核对点

a. S1 是否只实现最终运行时内核，未提前实现 S2+ 业务能力（无来源镜像、无 Book 编译、无知识/证据/规范/实验业务代码）；
b. 是否使用正式实现而非临时/假实现（配置、存储、迁移、插件、Provider、文件事务、备份恢复、事件、日志、错误、路径安全均为真实能力）；
c. 冻结契约是否未变（21 个 Schema 与 c09cd35 一致；无未经 ADR 的修改）；
d. 是否有将本机临时路径/用户名硬编码进产品代码（只允许出现在文档与测试中）；
e. 配置优先级（DEFAULT<USER<PROJECT<ENV）与“不静默覆盖用户配置”是否落实；
f. 数据库迁移升级/降级/幂等、存储版本兼容检查是否落实；
g. 路径穿越防护（含符号链接逃逸）是否落实；
h. REVIEW_REQUIRED 与确定性失败是否在错误模型中分离；
i. 备份恢复是否带哈希校验与失败回滚；
j. 测试是否覆盖用户要求的全部类别（单元/集成/契约/失败回滚/路径安全/配置优先级/迁移升降级/幂等/跨平台）；
k. S0 契约回归（tests/contract + 5 个 validate-*）是否全部退出码 0。

## 输出格式

最终回答输出中文审查报告，分三节：

1. **BLOCKER（阻断问题）**：注明文件路径与依据；没有则写“无”；
2. **WARNING（建议）**：不阻断但值得改进；
3. **INFO（通过项）**：逐条列出已核验的核对点与命令退出码。

只报告可验证的事实；不确定的不要猜测。若发现 BLOCKER，必须明确指出文件与问题，不要自行修复。
