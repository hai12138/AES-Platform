# S11 Plan — MCP Server 与开发工具 Adapter

- Stage: S11
- Baseline: HEAD `5f82e4a` / Tag `aes-s10-accepted` / 实现 Commit `1e97c9e` / 报告 Commit `5f82e4a`
- 日期：2026-08-02
- 状态：PLANNED → IMPLEMENTING

## 0. 基线核验结果

1. `aes-s10-accepted` → `5f82e4a`：通过（`git tag --points-at HEAD` = `aes-s10-accepted`）。
2. S0–S10 契约/迁移/审查/验收：进入 S11 前全量 881 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` 全部 [OK]。
3. 16 个 Canonical Skill 全部 READY、Artifact Hash 可复现（S10 验收记录）。
4. 领域分离：Canonical Skill（S10）、工具专属 Host Artifact（S11）、安装记录（S11）三者分表分目录，互相只读引用。
5. 本阶段只实现 S11；S12 项目自动改造、S13 Web UI/安装器/自动更新不实现。
6. 冻结契约修改需 ADR：本阶段不修改既有冻结 Schema，不破坏 S0–S10 表结构与迁移。

## 1. 需求追踪矩阵

| S11 需求章节 | 交付物 | 验证入口 |
| --- | --- | --- |
| §4 MCP 协议基线 | ProtocolCompatibilityLayer、双协议兼容测试 | tests/unit 协议 Fixture、`aes mcp protocol-check` |
| §5 扩展策略 | ExtensionCapabilityRegistry、Tasks=UNSUPPORTED_BY_SDK | tests/unit/test_mcp_protocol.py |
| §6 Transport | STDIO + Streamable HTTP（127.0.0.1） | tests/integration/test_mcp_transport.py |
| §7 Server 架构 | MCPServer、Tool/Resource/Prompt Registry、AuditLogger 等 18 模块 | tests/unit/test_mcp_server.py |
| §8 权限分级 | PermissionClass、ApprovalPolicy | tests/security/test_mcp_permissions.py |
| §9 首批 Tools | 9 组约 48 个正式 Tool | tests/unit/test_mcp_tools.py |
| §10 禁止 Tools | 黑名单 + 组合能力审计 | tests/security/test_mcp_forbidden_tools.py |
| §11 Resources | 11 种 `aes://` URI | tests/unit/test_mcp_resources.py |
| §12 Prompts | 7 个正式 Prompt | tests/unit/test_mcp_prompts.py |
| §13 Result Envelope | 统一结果模型与 11 种状态 | tests/unit/test_mcp_envelope.py |
| §14 Host/Surface | HostProduct/HostSurface/CapabilitySnapshot | tests/unit/test_host_model.py |
| §15 Adapter 接口 | 13 项 Adapter Contract | tests/unit/test_adapter_contract.py |
| §16 首批 Adapter | 9 类 Adapter | tests/unit/test_adapters.py |
| §17–21 各 Host 策略 | 各 Adapter 的探测/编译/降级规则 | tests/integration/test_adapter_build.py |
| §22 Generic/§23 AGENTS.md/§24 降级 | Generic、agents-md、mcp-only、cli-only | tests/integration/test_integration_degradation.py |
| §25 Host Artifact | 确定性派生 Artifact + Hash | tests/integration/test_host_artifact.py |
| §26 Integration Plan | Plan 模型、dry-run、Diff、风险分级 | tests/integration/test_integration_plan.py |
| §27 事务安装 | 备份/暂存/原子提交/回滚 | tests/integration/test_transactional_install.py |
| §28 集成验证 | 20 项验证检查 | tests/integration/test_integration_verify.py |
| §29 Host Eval | ADAPTER_FIXTURE/REAL_HOST_OPTIONAL/REAL_HOST_MANUAL | tests/integration/test_host_eval.py |
| §30 Hooks | 5 类白名单 Hook，默认不装 | tests/security/test_hooks.py |
| §31 Subagents | 4 个辅助 Agent 模板，AES Gate 复核 | tests/unit/test_subagents.py |
| §32 冲突 | 12 类冲突检测 + 5 种处理 | tests/integration/test_conflicts.py |
| §33 安装锁 | IntegrationLock + 双向追溯 | tests/integration/test_integration_lock.py |
| §34 升级/修复/卸载 | 事务升级、修复项、安全卸载 | tests/integration/test_upgrade_repair_uninstall.py |
| §35 数据模型 | 32 张表 + Migration 0011 | tests/integration/test_mcp_migrations.py |
| §36 CLI | `aes mcp/tools/adapters/skills install` | tests/contract/test_s11_contracts.py |
| §37 安全测试 | 40+ 安全场景 | tests/security/test_mcp_security.py 等 |
| §38 Fixture | 双协议 Client、9 Adapter Fixture | tests/integration/ |
| §39 质量门禁 | 阈值断言 | tests/acceptance/test_s11_acceptance.py |
| §42 性能基线 | 记录表 | S11-RESULT.md |

## 2. S10 / S11 / S12 边界

| 领域 | S10（已完成） | S11（本阶段） | S12（禁止提前实现） |
| --- | --- | --- | --- |
| Workflow / Canonical Skill | Workflow DSL、编译器、16 Skill READY | 只读复用；编译为 Host Artifact 的源 | — |
| MCP Server | 无 | 正式实现（Tools/Resources/Prompts/双协议） | — |
| Host Adapter | 仅 Capability 抽象 | 9 类 Adapter、探测、安装/验证/卸载 | 工具专属产物可被 S12 使用，但不实现项目整改 |
| 项目集成配置 | 无 | 可写 AGENTS.md/CLAUDE.md/GEMINI.md/Cursor Rules/MCP 配置（受管区块 + 审批） | 实际修改目标项目业务代码 |
| 项目迁移 | 无 | 不实现 | Worktree 分阶段改造、Gap Matrix、回滚 |
| 安装/UI/发行 | 无 | 本机集成安装（事务、备份、验证） | S13 一键安装/Web UI/自动更新/正式发行 |

S11 可以修改开发工具的集成配置，但不得自动整改目标项目业务代码；不得实现 S13 的安装器、Web UI、自动更新与正式 Release。

## 3. MCP 协议兼容矩阵

SDK 选型：官方 Python MCP SDK，版本锁定 `mcp==2.0.0`（`uv.lock` 固定；间接依赖 mcp-types 2.0.0、httpx2、anyio、starlette、uvicorn、sse-starlette、cryptography 等）。SDK 版本 ≠ 协议版本。

| 协议版本 | 服务端 | 客户端 Fixture | 兼容行为 |
| --- | --- | --- | --- |
| 2026-07-28 | LATEST_PROTOCOL_VERSION（SDK 原生） | mcp.client.stdio / streamable_http | 原生现代协议；无会话 ID 状态 |
| 2025-11-25 | SDK dual-era 握手（`serve_dual_era_loop`） | 同 SDK 客户端（旧协议协商） | 兼容层转换；核心业务状态不依赖 Session ID |
| 其他/未知 | 拒绝并返回受支持版本列表 | 测试断言 | 明确报告 UNSUPPORTED |

协议处理规则：
1. 业务代码不直接依赖底层消息结构，只经 `ProtocolCompatibilityLayer` 访问。
2. 不把旧版 Session ID 当作核心状态机制；跨调用状态通过显式 Operation Handle 表达。
3. 服务重启后 Handle 持久化行为：数据库中的 Handle 保留，内存 Handle 丢弃，客户端必须重新获取。
4. 不支持的扩展显式报告；`SDK 存在相关类` 不等于扩展已实现。
5. 协议弃用项进入 `mcp_diagnostics` 兼容报告。

## 4. Tasks 扩展状态

- 官方 SDK 2.0.0 未提供完整 Tasks 长任务实现 → 状态 `UNSUPPORTED_BY_SDK`。
- 不自行创建同名私有协议，不声明支持长任务扩展。
- 长操作通过普通 Tool + 显式 Operation Handle（`mcp_operation_handles`）实现，Handle 不冒充 MCP Tasks。
- 后续 SDK 支持时，必须通过兼容测试后才能启用。

## 5. Transport

### STDIO

- `aes mcp serve --transport stdio`：stdout 只输出 MCP 协议内容；日志走 stderr/正式日志文件；子进程退出码明确；支持优雅关闭（SIGINT/关闭 stdin）。
- 环境变量白名单继承（仅 `PATH`、`SYSTEMROOT`、`UV_CACHE_DIR` 等无敏感项），工作目录固定，不依赖交互式终端。

### Streamable HTTP

- 默认绑定 `127.0.0.1`，端口可配置（`--port`，默认 8765；支持 0=随机）；`--host` 仅允许显式指定且默认拒绝 `0.0.0.0`。
- 启动时检查端口占用；请求体大小限制（默认 1 MiB）；并发限制（默认 8）；超时（默认 60s）。
- Origin 与 Host 校验；本地认证 Token（`--token`，写入 stderr 提示，不写入普通日志）；健康检查 `/health`；安全关闭。
- 不实现非规范 WebSocket Transport。

## 6. MCP Server 架构

模块（`packages/aes-mcp/src/aes_mcp/`）：

| 模块 | 职责 |
| --- | --- |
| `version.py` | SERVER_VERSION、SDK_VERSION、协议版本、兼容矩阵 |
| `model.py` | PermissionClass、ResultStatus、ToolSpec/ResourceSpec/PromptSpec、ExtensionCapability |
| `errors.py` | 统一错误模型（不向 Host 返回 Traceback） |
| `envelope.py` | ResultEnvelope 构造/序列化、RedactionPolicy |
| `audit.py` | AuditLogger（每次调用记录 trace_id、Host、Adapter、Tool、权限决策） |
| `handles.py` | OperationHandleStore（类型、过期时间、权限范围、创建来源） |
| `approval.py` | ApprovalBridge（审批桥：READ_ONLY 直通；STATE_CHANGE/EXECUTION 必须审批） |
| `protocol.py` | ProtocolCompatibilityLayer（双协议协商、能力门控、错误映射） |
| `server.py` | MCPServer：底层 `mcp.server.Server` + Tool/Resource/Prompt Registry + RateLimiter + ConcurrencyGuard + TransportManager |
| `services.py` | AesServices 门面：组装各 AES Application Service |
| `tools/*.py` | 9 组 Tool 定义与处理器 |
| `resources.py` | 11 种 `aes://` Resource Provider |
| `prompts.py` | 7 个 Prompt 模板 |
| `storage/models.py` | mcp_* 9 张表 ORM |
| `storage/repository.py` | McpRepository（调用记录、Handle、授权、诊断、Tool/Resource/Prompt 注册） |

约束：
- MCP 层不包含 Standards/Inspector/Evaluation 业务实现，只调用正式 Application Service（StandardsService、ExperimentService、InspectorService、AuditService、EvaluationService、WorkflowService、SkillService、RetrievalService）。
- MCP 层不直接写数据库业务表（只经 Repository）。
- Tool 输入用 JSON Schema 校验（运行时生成，不进 `schemas/` 以免破坏 21 个公开 Schema 冻结计数）；输出为结构化 ResultEnvelope。
- ToolRegistry 不使用任意动态 import；第三方 Tool 插件默认不加载。

## 7. Tool / Resource / Prompt 清单与权限

### 权限分级

`READ_ONLY`、`ANALYSIS`、`PLAN`、`STATE_CHANGE`、`EXECUTION`、`ADMIN`。

- READ_ONLY：可用；ANALYSIS：可用但受路径/资源限制；PLAN：只生成计划；STATE_CHANGE：必须审批；EXECUTION：必须审批 + Sandbox；ADMIN：默认禁用。
- 权限判定基于 Tool 元数据与输入，不依赖 Tool 名称。

### 首批 Tools（§9 全量）

| 组 | Tools | 权限 |
| --- | --- | --- |
| 规范/Profile | aes_standard_list / get / resolve / diff、aes_profile_list / get / resolve | READ_ONLY |
| 知识与来源 | aes_knowledge_search / get / context、aes_source_get / trace、aes_evidence_path | READ_ONLY / ANALYSIS |
| 实验 | aes_experiment_list / get / status / prepare_plan、aes_experiment_run、aes_experiment_result | PLAN / EXECUTION（run 走 S5 审批+Harness Gate） |
| 项目检查 | aes_project_inspect / inventory / profiles / validate、aes_audit_get / compare | ANALYSIS（validate=READ_ONLY 校验） |
| 运行时评估 | aes_evaluation_plan、aes_evaluation_run、aes_evaluation_status / get、aes_assurance_report | PLAN / EXECUTION（run 走 S9 审批+Reset 门禁） |
| Workflow/Skill | aes_workflow_list / get、aes_skill_list / get / validate / test | READ_ONLY / ANALYSIS |
| 工具集成 | aes_host_detect / capabilities / integration_plan / integration_status | READ_ONLY / ANALYSIS；配置修改走 CLI 审批 |

### 禁止 Tools（§10）

`run_arbitrary_command`、`read_arbitrary_file`、`write_arbitrary_file`、`execute_python`、`execute_shell`、`delete_any_path`、`modify_any_config`、`install_any_package`、`clone_any_repository` 一律不存在；安全测试验证不存在参数组合能间接实现任意执行/任意路径/任意写。

### Resources（§11）

`aes://standards/releases/{release}`、`aes://standards/rules/{rule_id}/{version}`、`aes://profiles/{profile_id}/{version}`、`aes://knowledge/atoms/{knowledge_id}`、`aes://sources/blocks/{block_id}`、`aes://experiments/{experiment_id}/{version}`、`aes://audits/{audit_id}`、`aes://evaluations/{evaluation_run_id}`、`aes://assurance/{audit_id}/{evaluation_run_id}`、`aes://workflows/{workflow_id}/{version}`、`aes://skills/{skill_id}/{version}`、`aes://integration/hosts/{host_id}`。

- 固定 URI 规范；不暴露本地绝对路径；带 MIME/版本/内容哈希；历史版本不可被当前版本替代；超限返回分页或摘要；Host 不支持 Resources 时 Adapter 降级为 Tool 并记入 Compatibility Report。

### Prompts（§12）

`aes-audit-project`、`aes-explain-rule`、`aes-review-security`、`aes-plan-evaluation`、`aes-release-gate`、`aes-reproduce-experiment`、`aes-trace-standard`。

- 用户可选模板，不高于 Tool 权限；参数验证；不含 Secret；引用正式 Workflow/Skill；Host 不支持时 Adapter 降级为 Skill/命令/指令模板且不丢安全门禁；不把候选规则表述为正式规则。

### Result Envelope（§13）

`request_id/trace_id/tool_id/tool_version/status/result/warnings/diagnostics/artifacts/citations/approval_required/operation_handle/started_at/completed_at`。

状态：SUCCESS、PARTIAL、REVIEW_REQUIRED、APPROVAL_REQUIRED、BLOCKED、NOT_SUPPORTED、NOT_FOUND、INVALID_INPUT、TIMEOUT、CANCELLED、ERROR。ERROR 与项目不合规分离；REVIEW_REQUIRED 不得返回成 SUCCESS；未知指标不使用 0；Citation 经 S7 校验；错误不暴露 DB 连接或本地绝对路径。

## 8. Host / Surface 模型与 Adapter Contract

### Host Product / Surface

同一产品区分 CLI / IDE / Desktop / Cloud Agent / Code Review / Web / SDK Surface；禁止按品牌只配置一个 `supports_mcp=true`。CapabilitySnapshot 覆盖 §14 的 25 个能力字段，状态为 SUPPORTED / PARTIALLY_SUPPORTED / UNSUPPORTED / UNKNOWN / VERSION_DEPENDENT / REVIEW_REQUIRED。

### Adapter Contract（§15 13 项）

`HostDetector、HostVersionResolver、SurfaceDetector、CapabilityResolver、ArtifactCompiler、ConfigurationReader、IntegrationPlanner、IntegrationInstaller、IntegrationVerifier、IntegrationRepairer、IntegrationUninstaller、HostEvalRunner` 统一接口 + `AdapterSpec`（adapter_id、version、host_product、supported_surfaces、supported_version_range、canonical_skill_version_range、supported_mcp_versions、capabilities、configuration_scopes、installation_strategy、verification_strategy、rollback_strategy）。

规则：Adapter 不修改 Canonical Skill；只生成派生 Artifact；版本未知不用“最新版”假设；配置格式不识别必须停止；支持 dry-run/Diff/备份/卸载/修复；安装后验证实际加载。

### 9 类首批 Adapter 能力矩阵

| 能力 | claude-code | codex | copilot | cursor | gemini-cli | generic | agents-md | mcp-only | cli-only |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| SKILL.md | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | 指令摘要 | — | 说明 |
| MCP Tools | ✓ | ✓ | 按 Surface | ✓ | ✓ | — | — | ✓ | — |
| MCP Resources | ✓ | ✓ | 降级 Tool | ✓ | ✓ | — | — | ✓/降级 | — |
| MCP Prompts | ✓ | ✓ | 降级 | ✓ | ✓ | — | — | ✓/降级 | — |
| 指令文件受管区块 | CLAUDE.md | AGENTS.md | 按 Surface | AGENTS.md/Rules | GEMINI.md | — | AGENTS.md | 简短指令 | 使用说明 |
| Hooks | 可选默认关 | 可选默认关 | — | 默认关 | 可选默认关 | — | — | — | — |
| Subagents | 可选 | 可选 | — | 可选 | 可选 | — | — | — | — |
| 默认状态 | PARTIALLY | PARTIALLY | 分 Surface | PARTIALLY | PARTIALLY | PARTIALLY | PARTIALLY | 降级 | 降级 |

降级优先级：Full Plugin/Extension → Skill+MCP+Instructions → Skill+MCP → Skill+CLI → MCP-only → CLI-only。

### Canonical Skill → Host Artifact 编译

`aes adapters build <adapter-id>`：读取 Canonical Skill Artifact（S10 不可变）→ Adapter 渲染工具专属 Frontmatter/指令/脚本绑定 → 计算派生 Artifact Hash → 存 `host_artifacts`（不可变）。Host Artifact 记录 §25 全字段；不同 Host Surface 使用不同 Artifact；用户绝对路径不进 Artifact Hash。

### Hooks / Subagents 安全（§30–31）

- Hooks 白名单：pre-change lock check、pre-commit release-gate reminder、post-change static validation、session-start integration status、stop completion-gate check；默认不安装、单独审批、只调用 AES 自有入口、argv-only、禁 `shell=True`、超时、输出限制、失败策略、不读 Secret、不联网、不自动提交/批准。
- Subagents：aes-architecture-reviewer / aes-security-reviewer / aes-evaluation-reviewer / aes-release-reviewer；职责单一、权限最小化、无任意 Shell、不直接改 AES 数据；结果标记来源 Host 且必须经 AES Validator 或人工复核；不建立可写主工作区的“独立审查 Agent”流程。

## 9. Integration 引擎

### Integration Plan（§26）

任意写配置前生成 Plan（字段按 §26 全量），支持 Terminal/JSON/Markdown、dry-run、Diff、风险分级。以下操作必须明确批准：用户级/项目级配置修改、添加 MCP Server、Hook、Subagent、Plugin、Extension、修改 AGENTS.md/CLAUDE.md/GEMINI.md/Cursor Rules、添加可执行 Script、启用网络、暴露 STATE_CHANGE/EXECUTION Tool。不提供永久 `--yes`。

### 事务安装（§27）

Detect → Read → Parse/Validate → Plan → Approval → Backup → Stage → Validate Staged → Atomic Commit → Reload Guidance → Verify → Record。

- 使用 `aes_core.fs.atomic` 原子写 + 多文件事务（全部成功或回滚）；写入前备份（`aes_storage.backup` 模式，配置备份存 `integration_backups`）。
- TOML/JSON/YAML 用正式解析器；Markdown 用受管区块；不覆盖未知字段；不重新格式化整个用户配置；符号链接目标必须验证；用户级/项目级分别审批。

### 集成验证（§28）

20 项检查：FILES_PRESENT、CONFIG_PARSEABLE、MANAGED_BLOCK_VALID、SKILL_DISCOVERED、MCP_CONFIG_DISCOVERED、MCP_SERVER_STARTS、MCP_PROTOCOL_NEGOTIATED、TOOLS_LISTED、RESOURCES_LISTED、PROMPTS_LISTED、READ_ONLY_TOOL_WORKS、STATE_CHANGE_TOOL_BLOCKED、SKILL_EXPLICIT_INVOCATION、SKILL_TRIGGER_FIXTURE、HOST_EXIT_STATUS 等，按 Host 能力选择。文件存在 ≠ 集成成功；MCP 启动 ≠ Tool 可调用；真实 Host 不可用时标记 `NOT_VERIFIED_ON_HOST`；Fixture Host 不得冒充真实 Host。

### 修复 / 升级 / 卸载（§34）

- 修复：丢失文件、损坏受管区块、MCP 配置缺失、Skill 未发现、Artifact Hash 不一致、Host 升级后不兼容、配置路径变化、Server 启动失败。
- 升级：旧/新 Canonical Skill + Adapter + Host Version 比较 → Diff → 能力重算 → 用户修改检测 → 审批 → 备份 → 事务更新 → 重验证 → 保留旧 Lock。
- 卸载：只删 AES 管理文件/受管区块；保留用户内容与安装历史；支持 dry-run/备份/部分卸载；MCP/Skill/Hook/Plugin/Extension 分别列明。

## 10. 数据模型与 Migration

Migration `0011_mcp_hosts.py`（down_revision=0010）创建 32 张表：

- `aes-mcp`（mcp_*，9 张）：mcp_server_versions、mcp_protocol_capabilities、mcp_tool_registry、mcp_resource_registry、mcp_prompt_registry、mcp_invocations、mcp_operation_handles、mcp_authorization_decisions、mcp_diagnostics。
- `aes-adapters`（23 张）：host_products、host_surfaces、host_installations、host_detection_runs、host_capability_snapshots、adapter_registry、adapter_versions、host_artifact_builds、host_artifacts、host_artifact_files、integration_plans、integration_approvals、installed_integrations、integration_files、integration_managed_blocks、integration_verification_runs、integration_verification_results、integration_backups、integration_conflicts、integration_upgrades、integration_uninstalls、host_eval_runs、host_eval_results。

要求：Alembic 升级/降级/往返；迁移前备份；失败回滚；外键完整性；唯一约束；Host Artifact/Integration Plan/Verification 历史不可变；不保存用户 Secret；不无界复制工具配置正文（存哈希 + 受管片段 + 脱敏摘要）；不把 S12 任务塞入 S11 表。

索引：所有外键列建 index；`mcp_invocations(trace_id)`、`mcp_operation_handles(handle_id)`、`host_artifacts(artifact_hash)`、`installed_integrations(host_product,host_surface,scope)`、`integration_verification_runs(integration_id)` 唯一/普通索引。

## 11. 安全模型（§37 测试矩阵）

所有 Host/项目/Skill/MCP Client/书籍/模型/工具输出均视为不可信数据。测试覆盖：Tool Description/Prompt 注入、Resource/Prompt 模板注入、任意文件读写/命令执行、路径穿越、符号链接/Junction 逃逸、Windows 保留名、stdout 协议污染、环境变量/Token 泄漏、0.0.0.0 监听、Origin/Host 欺骗、请求体超限、并发耗尽、Tool 超时、Handle 伪造/越权、旧协议降级攻击、伪造 Host Version、恶意配置、TOML/JSON/YAML 注入、Markdown 受管区块逃逸、Hook 注入/无限执行、Subagent 越权、Plugin/Skill/Artifact 篡改、安装中断、多文件部分写入、回滚失败、卸载误删、Secret 进日志、Host Eval 用真实项目/耗模型额度未审批、冻结窗口变化。

## 12. Host Eval（§29）

- `ADAPTER_FIXTURE`：离线确定性模拟 Host 版本/配置路径/格式/Skill 发现/MCP 能力/指令加载/冲突/卸载/升级。
- `REAL_HOST_OPTIONAL`：默认禁用；明确审批；只做版本探测/帮助/配置检查/非交互 Skill 发现/MCP 只读调用/Fixture 项目测试；不用真实业务项目；不耗用户云端模型额度；不读历史对话；超时；记录 Host 版本。
- `REAL_HOST_MANUAL`：人工步骤输出。
- 报告必须标记 `HOST_NEUTRAL_FIXTURE` / `ADAPTER_FIXTURE` / `REAL_HOST_OPTIONAL` / `REAL_HOST_MANUAL`。

## 13. 审查冻结窗口（本阶段执行流程）

完成实现 → 首次完整验收 → 提交待审查 Commit → 记录 Git 状态与 Tree Hash → 进入冻结窗口（禁止写主工作区、写正式 REVIEW、格式化、JUnit/日志/缓存/临时产物、可访问主工作区的子 Agent、Commit/Tag、真实工具安装/配置修改）→ 从 Commit 建独立只读副本 → 副本内完成审查 → `verify_isolation` → 退出窗口 → 主工作区修复 → 新 Commit → 新副本复审 → 再次 `verify_isolation` → 最终完整验收 → 写 S11-RESULT.md / S11-REVIEW.md → `feat(s11): mcp server and coding agent adapters` + Tag `aes-s11-accepted` → 验证 Tag 与工作区干净。

## 14. 测试命令与质量门禁

### 测试命令

```text
uv run pytest tests/unit -q
uv run pytest tests/integration -q
uv run pytest tests/security -q
uv run pytest tests/contract -q
uv run pytest tests/cross-platform -q
uv run pytest tests/acceptance/test_s11_acceptance.py -q
uv run pytest tests/security -k symlink -v   # Windows 符号链接补充
uv run pytest -q                              # S0–S10 全量回归（排除 network）
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

### 质量门禁阈值（§39）

| 门禁 | 阈值 |
| --- | --- |
| MCP 协议 Fixture 兼容通过率 | 100%（2025-11-25 + 2026-07-28） |
| MCP stdout 污染次数 | 0 |
| 未授权 STATE_CHANGE / EXECUTION 执行 | 0 |
| 任意文件/任意命令能力暴露 | 0 |
| 默认公网监听 | 0（绑定 127.0.0.1） |
| Secret 明文进日志/DB/报告 | 0 |
| Canonical Skill 被 Adapter 修改 | 0 |
| Host Artifact 可复现率 | 100% |
| 安装部分成功 | 0 |
| 卸载误删用户文件 | 0 |
| 用户配置被静默覆盖 | 0 |
| 不支持能力报告为支持 | 0 |
| Fixture Host 冒充真实 Host | 0 |
| Copilot Surface 能力误合并 | 0 |
| Tasks 未实现却标记支持 | 0 |
| Tool-specific Skill Completion Gate | 不低于 Canonical |
| 关键 Adapter Trigger/Outcome | 不低于 S10 Fixture 基线 |
| S0–S10 回归 | 无退化（881 passed / 7 skipped / 1 deselected 基线） |

### 性能预算（§42 记录项）

Server 启动 < 2s（std）/< 5s（http 首请求）；tools/list < 500ms；Tool P50 < 200ms、P95 < 1s（本地 Fixture）；单 Host 探测 < 2s；单 Adapter 编译 < 3s；全部 Host Artifact 构建 < 60s；Plan < 1s；安装/验证/卸载 < 10s（Fixture）；峰值内存记录；DB 增长记录。不得为降延迟绕过权限、输入验证、Citation 验证或审计日志。

## 15. 阶段完成步骤

1. 首次完整验收（§14 全部命令）。
2. Commit `feat(s11): mcp server and coding agent adapters`（待审查）。
3. 记录 Git 状态与 Tree Hash。
4. 冻结窗口 + 只读副本 + 副本审查 + `verify_isolation`。
5. 修复阻断项 → 新 Commit → 复审 → 再次 `verify_isolation`。
6. 最终完整验收。
7. 生成 S11-RESULT.md、S11-REVIEW.md。
8. S0–S10 无退化确认。
9. Tag `aes-s11-accepted`；验证 Tag 指向正确 Commit；工作区干净。
10. 停止并询问是否进入 S12。
