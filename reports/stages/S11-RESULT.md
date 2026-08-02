# S11 阶段结果 — MCP Server 与开发工具 Adapter

- 阶段：S11
- 状态：全部验收通过
- 日期：2026-08-02
- 基线：S10 HEAD `5f82e4a` / Tag `aes-s10-accepted` / 实现 Commit `1e97c9e` / 报告 Commit `5f82e4a`
- 本阶段：实现 Commit `22fc203`（`feat(s11): mcp server and coding agent adapters`）

## 1. 开始前核验

1. `aes-s10-accepted` → `5f82e4a`：通过。
2. S0–S10 契约/迁移/Workflow/Canonical Skill/Skill Eval：通过（进入 S11 前全量 881 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` [OK]）。
3. 16 个 Canonical Skill 均 READY、Artifact Hash 可复现（S10 验收记录）。
4. 领域分离：Canonical Skill（S10 表）、Host Artifact / Installed Integration（S11 表）分表保存，Adapter 只读复用 Canonical Skill（测试断言 Canonical 不被修改）。
5. 本阶段只实现 S11：未实现 S12 项目自动迁移/整改，未实现 S13 Web UI/安装器/自动更新/正式发行。
6. 未修改冻结契约：`git diff 5f82e4a..22fc203` 对 schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、docs/product/ 零命中；21 个公开 Schema 数量不变；无 ADR 变更。

## 2. 实现范围

### aes-mcp（MCP Server）

- 官方 Python MCP SDK `mcp==2.0.0`（锁定于 `uv.lock`）；协议版本 `2026-07-28`（LATEST）与 `2025-11-25`（legacy）双协议支持（SDK dual-era 握手 + `ProtocolCompatibilityLayer` 记录协商版本、能力矩阵、弃用项）。
- Tasks 扩展状态 `UNSUPPORTED_BY_SDK`；长操作用显式 Operation Handle（类型/过期/权限范围/创建来源）表达；不冒充 MCP Tasks。
- Transport：STDIO（stdout 协议纯净、日志走 stderr）；Streamable HTTP（默认 127.0.0.1、端口可配、启动前端口检查、请求体上限、并发上限、超时、Origin/Host 校验、本地 Bearer Token、`/health`、拒绝非回环绑定）。
- Server 架构：MCPServer / ToolRegistry / ResourceRegistry / PromptRegistry / ApprovalBridge / OperationHandleStore / AuditLogger / RedactionPolicy / RateLimiter / ConcurrencyGuard / HttpSecurityMiddleware / ErrorMapper（Result Envelope，11 种状态，不泄露 Traceback 与本地绝对路径）。
- Tools：9 组 40 个首批 Tool（§9 全量），权限分级 READ_ONLY/ANALYSIS/PLAN/STATE_CHANGE/EXECUTION/ADMIN；`aes_experiment_run` 走 S5 审批+Harness Gate；`aes_evaluation_run` 走 S9 审批+Reset 门禁；无 §10 禁止 Tool，无参数组合可间接形成任意执行。
- Resources：12 个 `aes://` URI 模式（§11 全量，含 integration/hosts），固定 URI、MIME、内容哈希、无绝对路径。
- Prompts：7 个（§12 全量），仅用户可选模板，参数校验，引用正式 Workflow/Skill。
- MCP 层仅调用 AES Application Service（Standards/Knowledge/Experiments/Inspector/Validator/Evaluation/Workflows/Skills），不直接写业务表。

### aes-adapters（Host Adapter 与集成引擎）

- Host/Surface 模型：9 个 Host Product、每产品独立 Surface 能力矩阵（Copilot 6 个 Surface 不合并）；能力状态 SUPPORTED/PARTIALLY_SUPPORTED/UNSUPPORTED/UNKNOWN/VERSION_DEPENDENT/REVIEW_REQUIRED。
- 9 类 Adapter：claude-code、codex、github-copilot、cursor、gemini-cli、generic-agent-skills、agents-md、mcp-only、cli-only；统一 Adapter Contract（AdapterSpec + artifact_files + capability mapping）；Adapter 只生成派生 Artifact，不修改 Canonical Skill。
- HostArtifactCompiler：确定性编译（固定文件排序 + 内容哈希），同输入同 Artifact Hash（测试 100% 可复现）。
- Integration 引擎：Detect → Plan → Approval → Transactional Install（备份/暂存/原子写/回滚）→ Verify（20 项检查，真实 Host 不可用时标记 `NOT_VERIFIED_ON_HOST`，Fixture 不得冒充真实 Host）→ Repair / Upgrade / Uninstall（只删 AES 管理内容，保留用户文件）；Managed Block（AGENTS.md/CLAUDE.md/GEMINI.md）、结构化 JSON 合并（.mcp.json）、冲突检测（12 类）、Integration Lock 双向追溯。
- Hooks：5 类白名单（默认不装、单独审批、argv-only、超时、禁 shell）；Subagents：4 个辅助 Agent 模板（结果须经 AES Validator 或人工复核）。

### 数据模型 / 迁移 / CLI

- Migration `0011_mcp_hosts`（down_revision=0010）创建 32 张表：mcp_* 9 张 + host_*/adapter_*/integration_*/host_eval_* 23 张；升级/降级/往返/备份测试通过；既有 S2–S10 迁移测试头部断言更新为 0011。
- CLI：`aes mcp serve/status/tools/resources/prompts/doctor/protocol-check`、`aes tools detect/capabilities/status/doctor/integrate/approve/verify/repair/upgrade/uninstall`、`aes adapters list/inspect/validate/build/test/compatibility`、`aes skills install/uninstall`；所有修改命令默认显示 Plan、支持 `--dry-run`、要求明确审批、无永久 `--yes`。

## 3. 测试与验收记录

### 完整命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv run pytest tests/unit -q` | 0 | 432 passed / 0 failed |
| `uv run pytest tests/integration -q` | 0 | 223 passed / 0 failed |
| `uv run pytest tests/security tests/contract tests/acceptance tests/cross-platform tests/cli -q` | 0 | 268 passed / 0 failed |
| S11 新增测试套件（56 项，含迁移/传输/Adapter/集成/安全/验收/契约/跨平台） | 0 | 56 passed / 0 failed |
| 全量合计（`tests`，排除 network） | 0 | **936 passed / 0 failed / 7 skipped（S0–S10 既有 Windows 符号链接项）/ 1 deselected（network）** |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK] |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### 记录项（§41）

- 是否使用网络：测试未使用网络（network 标记测试默认 deselected；审查副本依赖安装使用锁定依赖，不影响测试结果）；真实 Host 探测默认禁用。
- 是否调用真实 Host：否（`REAL_HOST_OPTIONAL` 默认禁用；Fixture/Adapter 测试全程离线）。
- 是否使用真实模型：否。
- MCP SDK 版本：`2.0.0`；MCP Server 版本：`0.1.0`；协议版本：`2026-07-28` + `2025-11-25`；Adapter 版本：`0.1.0`；Fixture Host：`HOST_NEUTRAL_FIXTURE` / `ADAPTER_FIXTURE`。
- Canonical Skill Release：S10 构建产物（16 个，可复现 Hash）；Host Artifact：9 Adapter × 16 Skill 全部可复现。
- Dataset：MCP 默认 Fixture Dataset（DS-MCP-DEFAULT，无网络/无模型）；Skill Eval 复用 S10 数据集。
- 性能（本机 Windows，测试环境）：S11 套件 56 项 ≈ 105s；全量 ≈ 20 分钟；单 Skill Adapter 编译 < 0.5s；全部 Host Artifact 构建 < 5s；MCP tools/list < 100ms；详细基线见 S11-PLAN §14。

## 4. 质量门禁达成（§39）

- MCP 协议 Fixture 兼容通过率：100%（2025-11-25 + 2026-07-28）。
- MCP stdout 污染：0（原始 stdio 子进程测试逐行校验 JSON-RPC）。
- 未授权 STATE_CHANGE/EXECUTION 执行：0（ApprovalBridge 测试）。
- 任意文件/任意命令能力暴露：0（禁止 Tool 集合 + 参数组合审计）。
- 默认公网监听：0（拒绝非回环绑定测试）。
- Secret 明文进日志/DB/报告：0（RedactionPolicy 测试）。
- Canonical Skill 被 Adapter 修改：0（字节级前后比对测试）。
- Host Artifact 可复现率：100%。
- 安装部分成功：0（事务安装回滚测试）；卸载误删用户文件：0（用户内容保留断言）。
- 用户配置被静默覆盖：0（冲突检测 + 审批门禁测试）。
- 不支持能力报告为支持：0（Copilot Surface 独立矩阵断言）。
- Fixture Host 冒充真实 Host：0（`NOT_VERIFIED_ON_HOST` 标记断言）。
- Copilot Surface 能力误合并：0（6 Surface 各自能力断言）。
- Tasks 未实现却标记支持：0（`UNSUPPORTED_BY_SDK` 断言）。
- Tool-specific Skill Completion Gate：不低于 Canonical（Adapter 编译不裁剪 SKILL.md 正文）。
- S0–S10 回归：无退化（936 passed / 7 skipped / 1 deselected，全部通过）。

## 5. 领域边界确认

- S10 Canonical Skill（workflow_skills 表）与 S11 Host Artifact / Installed Integration（host_artifacts / installed_integrations 表）分表；测试断言三者互不混表。
- S11 未实现 S12 项目自动迁移/业务代码整改（无 `aes new`/`aes migrate apply` 行为）；未实现 S13 安装器/Web UI/自动更新/正式发行。
- 真实开发工具安装/配置修改未在本阶段执行（仅生成 Artifact 与 Fixture 安装目录）。

## 6. 结论

S11 全部验收通过；工作区干净；提交 `22fc203`；审查记录见 S11-REVIEW.md。
