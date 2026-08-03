# S13 Plan — 本地安装、Web UI、更新与正式发行

- Stage: S13
- Baseline: HEAD `35ea4d5` / Tag `aes-s12-accepted` / 实现 Commit `e44abf1` / 报告 Commit `35ea4d5`
- 日期：2026-08-03
- 状态：PLANNED → IMPLEMENTING

## 0. 基线核验结果

1. `aes-s12-accepted` → `35ea4d5`：通过；工作区干净。
2. S0–S12 契约/迁移/CLI/MCP/Adapter/Workflow/Skill/审查/评估/迁移闭环：通过（S12 结束 984 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` [OK]）。
3. 16 个 Canonical Skill READY、Hash 可复现（S10/S11 记录）。
4. Migration 0001–0012 从空库连续升级：通过（0012 往返测试）。
5. S12 Project Lock / Baseline / Migration Plan / Stage Result / Acceptance 数据不可变：保持（0013 不改动 S1–S12 表语义）。
6. 本阶段只做产品化/安装/Web UI/更新/备份/发行；不新增规范领域、知识/实验模型、Validator 类型或迁移领域实体。
7. 冻结契约：不修改 schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/；如需修改先提交 ADR（本阶段无此类修改）。
8. 不推送远程 Git、不创建远程 Release、不上传安装包、不消耗外部发布凭证（本地 Tag/Artifact 除外）。

## 1. 需求追踪矩阵

| 章节 | 交付物 | 验证入口 |
| --- | --- | --- |
| §4 产品形态 | 标准安装 / Portable / 开发模式 | tests/integration/test_installer.py、test_portable.py |
| §5 平台 | Compatibility Manifest（4 平台，未真实验证标记 BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED） | tests/unit/test_release.py |
| §6 Runtime | AESRuntime/ProcessManager/Health/Operation/Shutdown | tests/unit/test_runtime.py |
| §7 正式 API | FastAPI `/api/v1/` 26 组路由 + Pydantic + OpenAPI | tests/contract/test_api_contract.py |
| §8 Web 安全 | Session/CSRF/CSP/CORS/Host/Origin/上传限制/转义 | tests/security/test_web_security.py |
| §9-§10 Web UI | React+TS+Vite，11 类页面 | web 前端 lint/typecheck/unit/build + tests/contract |
| §11 Operation | OperationManager（状态机、进度、幂等、取消、刷新恢复） | tests/unit/test_operations.py |
| §12 首次启动 | 离线 Setup 向导（检测/初始化/0001–0013/诊断/启动） | tests/integration/test_setup.py |
| §13 内置数据 | Standard/Profile/Workflow/Skill/Retrieval Fixture/Dataset | tests/integration/test_setup.py |
| §14 目录治理 | 11 类平台目录 + 脱敏 | tests/unit/test_dirs.py |
| §15 Secret | SecretStore/Reference/Resolver/Redactor（Keychain/Env/Session） | tests/unit/test_secrets.py |
| §16 配置 | UI 管理、来源展示、Diff、事务、Health 回滚 | tests/unit/test_settings.py |
| §17 诊断 | `aes doctor/system info/health/diagnostics` + Support Bundle 脱敏 | tests/integration/test_diagnostics.py |
| §18-§19 备份/恢复 | BackupService（一致性快照/清单/校验/加密可选）+ Restore（兼容检查/原子切换/回滚） | tests/integration/test_backup.py |
| §20-§24 更新/回滚 | UpdateService（Fixture 源、签名/校验、Plan、Apply、Rollback）+ 6 类回滚 | tests/integration/test_update.py |
| §25 Compatibility Manifest | 机器可读兼容矩阵 | tests/unit/test_release.py |
| §26-§28 安装/卸载 | Installer/Portable/Uninstaller Fixture（四档卸载） | tests/integration/test_installer.py |
| §29 Release Build | 干净 Checkout→构建→清单→校验→签名（Fixture/UNSIGNED_DEVELOPMENT_BUILD）→Fresh/Upgrade/Rollback/Uninstall 测试 | tests/acceptance/test_s13_acceptance.py |
| §30 SBOM/License | uv.lock + web deps SBOM、License 扫描、Third-party Notices | tests/unit/test_release.py |
| §31 签名 | ArtifactSigner/ManifestSigner/SignatureVerifier（Fixture 密钥；未签名=DEVELOPMENT_BUILD） | tests/unit/test_signing.py |
| §32 隐私 | 遥测关闭、无远程脚本/字体/CDN、无隐藏埋点 | tests/security/test_web_security.py |
| §33 日志 | JSON 结构化、trace_id、轮换、脱敏 | tests/unit/test_logging.py |
| §34 CLI | setup/ui/system/backup/update/release/install/uninstall | tests/contract/test_s13_contracts.py |
| §35 Migration 0013 | 30 张表；0001→0013 连续升级；0013 往返 | tests/integration/test_migration_0013.py |
| §36 API/前端契约 | OpenAPI Snapshot、TS 客户端类型、版本不匹配阻断 | tests/contract/test_api_contract.py + web typecheck |
| §37-§38 Fixture/安全 | 安装/首启/Web/备份/更新/发行 Fixture + 安全矩阵 | tests/security + integration + acceptance |
| §39 端到端 | 场景 A–F | tests/acceptance/test_s13_acceptance.py |
| §43 验收命令 | 全部命令执行并记录 | S13-RESULT.md |

## 2. S13 产品边界

S13 负责：本地 Runtime Orchestrator、FastAPI `/api/v1/`、React/TS/Vite Web UI 编译资源、首次启动向导、启动/停止/状态、一键安装（Fixture）、Portable、系统诊断、目录治理、Secret 管理、备份/恢复、更新/回滚、Release/Compatibility Manifest、SBOM/Notices、安装包/便携包（本地 Fixture）、卸载、文档、端到端验收、本地 Release Artifact、最终 Tag。

S13 不负责：新增核心业务域、云端 SaaS、多用户租户、公网控制台、云同步、未审批遥测、自动上传项目数据、自动推送 Git、自动发布到 GitHub、自动购买/调用模型、自动下载大模型、自动同步 `ai-agent-book`、自动更新正式规范、自动修改用户项目。

## 3. 最终产品形态与平台矩阵

- 标准本地安装：不要求 Python/Node/uv/Docker；用户级默认无需管理员；快捷入口或 CLI 启动；默认 127.0.0.1。
- Portable：解压即用；数据在 Portable 根受控目录；不写系统配置/PATH/服务；可整体迁移；不与标准安装混用数据；明确显示模式。
- 开发源码模式：`uv sync` + `uv run aes ...` 继续支持（不作为普通用户前提）。
- 平台：Windows 10/11 x86_64、Linux x86_64、macOS arm64、macOS x86_64；未真实验证平台标记 `BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED`；路径/权限/端口/进程用平台抽象；不硬编码 `D:\product\...`；Windows 长路径/保留名/Junction 处理；未完成的 Gatekeeper/签名/公证不声称完成。

## 4. Runtime Orchestrator 与 Operation

- 模块：AESRuntime、ProcessManager（单实例 PID/锁文件、端口冲突检测、崩溃锁恢复）、APIService、WebAssetService、DatabaseManager、VectorIndexManager、MCPServiceManager、OperationManager、HealthService、UpdateService、BackupService、BrowserLauncher、ShutdownCoordinator。
- Runtime 状态：STOPPED/STARTING/READY/DEGRADED/BUSY/UPDATING/RESTORING/STOPPING/FAILED；CLI 与 API 可查询；优雅关闭（SQLite 事务完成后退出；Experiment/Evaluation/Migration/Update 明确中断策略；不留孤立子进程）；后台自启动默认关闭。
- Operation：PLANNED/WAITING_APPROVAL/QUEUED/RUNNING/CANCELLING/CANCELLED/COMPLETED/PARTIAL/BLOCKED/FAILED；进度来自后端；可取消操作显式声明；幂等 Key 防重复点击；刷新可恢复；失败保留诊断；Operation ID 是内部模型不冒充 MCP Tasks。

## 5. 正式 API 与 Web 安全

- FastAPI `/api/v1/`：System、Setup、Health、Sources、Book、Knowledge、Evidence、Experiments、Standards、Profiles、Retrieval、Projects、Audits、Evaluations、Assurance、Workflows、Skills、MCP、Hosts、Integrations、Migrations、Backups、Updates、Settings、Operations、Diagnostics（26 组）。
- 只调用正式 Application Service；OpenAPI 可生成并校验；Pydantic 请求/响应；S1 统一错误模型；长操作返回 Operation ID；分页；大报告 Artifact 引用；API 版本兼容策略。
- Web 安全：随机会话 Token（HttpOnly Cookie、SameSite=Strict）、CSRF（双提交/自定义头）、严格 CORS（同源）、Host/Origin 校验、CSP、X-Content-Type-Options、Frame 限制、请求/上传大小限制、速率/并发限制、Session 过期、敏感操作确认、HTML 转义、Markdown 安全渲染、禁远程脚本/字体/CDN、无默认遥测；本地 Token 不写日志；浏览器地址栏无 Token。

## 6. Web UI（React/TypeScript/Vite）

- Node 仅用于构建；安装包含编译后静态资源；前端/后端 API 契约自动校验（OpenAPI ↔ TS 类型）；TS 严格模式；错误边界；键盘操作；浅色/深色；中文优先；无远程依赖；UI 状态不代替后端事实；刷新不丢 Operation；错误页含 trace_id 与安全摘要；不展示 Python Traceback。
- 页面：Setup（首启向导）、Dashboard、Book/Sources、Knowledge/Evidence、Experiments、Standards/Profiles、Retrieval、Projects、Workflows/Skills、MCP/Hosts、System（Settings/Logs/Diagnostics/Operations/Backup/Restore/Update/About）。

## 7. 首次启动 / 内置数据 / 目录 / Secret / 配置

- 首启离线可完成：平台/权限检测→初始化目录→配置→SQLite→0001–0013 Migration→FTS5 验证→向量目录→内置 Standard/Profile/Workflow/Skill→会话密钥→诊断→启动 UI；默认不下载模型/不访问 GitHub/不同步书籍/不装开发工具/不改 AGENTS.md/不注册 MCP/不开遥测/不开机启动；可选操作单独批准。
- 内置数据：14 规范领域元数据、初始 Standard Release、10 Profile、16 Workflow、16 Canonical Skill、Retrieval Fixture、示例 Evaluation Dataset、Schema、Compatibility Matrix；`ai-agent-book` 按 S2 License Manifest 决定是否随包（本阶段默认只内置 Source Definition，正文需网络批准后同步）。
- 目录：install/config/data/cache/logs/artifacts/backups/runtime/updates/temporary；安装目录默认只读；可变数据不写安装目录（Portable 除外）；路径进入诊断前脱敏；不允许多实例写同一数据目录。
- Secret：SecretStore/Reference/Resolver/Redactor；支持 OS Keychain/Credential Manager/Secret Service、环境变量引用、会话输入、可选加密本地存储、删除/轮换/审计；DB 只存 Reference；UI 掩码；日志/Backup/Support Bundle 不含 Secret；Portable 无法安全持久化时警告；不自制弱加密。
- 配置：S1 优先级不变；UI 显示来源；ENV 覆盖只读；修改前 Diff；文件事务；Schema 校验；Health 失败自动回滚；Secret 字段只存 Reference；不静默移除未知字段；支持导出脱敏配置与恢复默认。

## 8. 诊断 / 备份 / 恢复 / 更新 / 回滚

- 诊断：`aes doctor`、`aes system info/health/diagnostics`；覆盖版本/Manifest/平台/目录权限/DB/Migration/FTS5/Vector/API/Web Assets/MCP/Host/Secret/端口/磁盘/锁/Backup/Update/Operation/日志/完整性；状态 OK/WARNING/DEGRADED/BLOCKED/ERROR/NOT_CONFIGURED/NOT_SUPPORTED；默认只读；Support Bundle 脱敏。
- 备份：Plan→Preflight→Quiesce→SQLite 一致性快照→Artifact/Config/Vector 元数据清单→校验和→可选加密→验证→不可变记录；默认不含项目源码/Secret 明文/Cache/临时文件/可重下模型/未授权外部目录。
- 恢复：选备份→校验→兼容检查→Plan→审批→当前状态备份→停止变更→暂存恢复→DB 完整性→Migration 兼容→原子切换→Health→提交/回滚；不允许恢复损坏/不兼容备份；不覆盖用户项目；失败自动回滚；恢复记录不可变。
- 更新：区分 Application/Source/Knowledge/Standard Release/Skill Release/Host Integration/Project Upgrade；手动触发、可关闭、访问前显示目标、只访问配置的 Release Source、TLS+签名校验、生成 Plan、不自动下载安装；定时检查默认关闭且只查元数据。
- 更新执行：Check→Manifest 签名→下载→校验和→Preflight→兼容分析→备份→停止变更→暂存→DB Migration→Health→切换→验证→提交；失败恢复旧版本；当前 READY 版本验证前不删除；更新完成前不报成功。
- 回滚：APPLICATION/DATABASE/CONFIG/WEB_ASSET/INTEGRATION_COMPATIBILITY/FULL_BACKUP_RESTORE；不可逆 Migration 阻断自动更新；回滚不修改项目锁；不删除新版本诊断证据；失败 BLOCKED。

## 9. Release / Compatibility / Installer / Portable / Uninstall / 发行构建

- Release Manifest：release_id/version/channel/commit/build_id/artifacts/checksums/signatures/schema_version/迁移范围/内置 Standard+Skill Release/MCP/Adapter/Web Asset Hash/Compatibility/SBOM/Notices/Release Notes（新功能/修复/Schema/安全/兼容/已知问题）；不可变；验证失败不安装。
- Compatibility Manifest：产品/Schema/Standard/Skill/MCP 协议+SDK/Adapter/Host Surface/Platform/Architecture/Python/SQLite/FTS/Vector/Web Asset/Project Lock/Backup Restore/升级与降级路径；机器可读；未验证组合不标记 SUPPORTED。
- Installer：Install/Repair/Upgrade/Uninstall；显示版本/License/位置/网络/PATH/快捷方式/开机启动；默认用户级、不开机启动、不改全局 PATH、不装 Hook、不注册 MCP、不下载模型、不访问网络；安装记录清单；事务安装（失败不留半成品、不静默覆盖、检测 Portable/标准冲突、快捷方式最后创建）。
- Portable：解压即用、受控数据目录、可迁移、模式显示。
- 卸载：REMOVE_APPLICATION_ONLY / _AND_CACHE / KEEP_DATA / ALL_DATA；默认保留数据；删除数据二次确认；显示目录；删除前可备份；不删目标项目/用户手写 AGENTS.md；Host Integration 走 S11；提示未卸载 MCP/Skill/Hook/Plugin/Extension；不宽泛递归删除未验证路径。
- 发行构建：Clean Checkout→依赖锁校验→全量测试→Schema 校验→前端构建→后端 Bundle→平台打包→License 扫描→SBOM→Secret 扫描→恶意模式扫描→Artifact Manifest→校验和→签名→Fresh/Upgrade/Rollback/Uninstall 测试→Release Candidate；构建时间不进入内容哈希；不包含 Cache/.env/Secret/Git 凭证/开发 DB/真实项目/未授权上游内容；路径与用户名不入 Artifact。
- SBOM/License：Python+Node+二进制组件清单、License Manifest、Third-party Notices、Bundled Source 清单；License 未知→BLOCKED/REVIEW_REQUIRED；不兼容不发行；`ai-agent-book` 遵守 S2 License Manifest。
- 签名：ArtifactSigner/ManifestSigner/SignatureVerifier；无密钥→`UNSIGNED_DEVELOPMENT_BUILD`；未签名不标记正式公开 Release；签名密钥不入库；Windows/macOS 与通用 Manifest 签名分开建模；本阶段使用测试签名（Fixture）并明确标记。
- 隐私：遥测/崩溃上传/使用数据/项目数据/模型输入输出上传默认关闭；无隐藏遥测；无第三方分析/远程埋点/远程字体；Support Bundle 手动导出并脱敏；更新检查不上传设备指纹。

## 10. 日志与 CLI

- 日志：runtime/api/ui/database/mcp/adapter/integration/experiment/evaluation/migration/update/backup/security/audit；JSON+trace_id；轮换/大小上限/保留期；Secret 与路径脱敏；不保存思维链；默认非 DEBUG。
- CLI：`aes setup [--portable] / status / reset`、`aes ui start/stop/status/open`、`aes system info/health/diagnostics/support-bundle`、`aes backup create/list/inspect/verify/restore/delete`、`aes update check/plan/download/apply/status/rollback/channel`、`aes release build/verify/manifest/compatibility/sbom`、`aes install status/repair`、`aes uninstall`；CLI 与 Web 共用 Application Service；危险操作 dry-run/Plan/备份/回滚/审批；无永久 `--yes`；Terminal+JSON；打包模式 CLI 不依赖源码目录。

## 11. 数据模型与 Migration 0013

30 张表：product_installations、product_runtime_instances、product_setup_runs、product_health_checks、product_operations、product_operation_events、product_settings、secret_references、backup_plans、backup_records、backup_files、restore_plans、restore_runs、release_manifests、release_artifacts、release_signatures、compatibility_manifests、update_channels、update_checks、update_plans、update_downloads、update_runs、update_rollbacks、installation_manifests、uninstall_runs、support_bundles、product_diagnostics、web_sessions、security_events。

要求：Alembic 0013（0001 连续升级、往返、备份、失败回滚）；外键/唯一约束；Release Manifest/Backup Record/Update Plan 不可变；历史 Operation 不覆盖；Session 过期；不存 Secret 明文；不无界保存 Web 请求；安装包二进制不入 SQLite（受控文件存储）；不改动 S1–S12 表语义。

## 12. 测试矩阵与端到端验收

- 测试命令：全量 pytest、前端 lint/typecheck/unit/build、API contract、OpenAPI snapshot、Migration 0001→0013 与 0013 往返、Installer/Portable Fixture、Fresh Install/Setup/Web 安全/Backup/Restore/Update/Rollback/Uninstall 验收、Release 可复现、SBOM/License/Secret 扫描、Artifact 校验、签名 Fixture、五项 `aes-dev validate-*`、S0–S12 全量回归。
- 端到端场景：A 全新离线安装（安装→首启→DB→UI→内置 Standard/Workflow/Skill→Doctor→Backup→卸载保留数据→重装→恢复）；B 来源与知识（批准网络→同步固定 Commit→Compile→Knowledge→Review→Search→Citation）；C 项目审查；D Host Integration；E 项目迁移（不动主工作区）；F 应用更新（旧版→数据→Check→Plan→Backup→Apply→Migration→Health→新版验证→Rollback→旧版数据验证）。

## 13. 质量门禁（§40）

普通用户安装无需 Python/Node/uv/Docker；默认公网监听 0；未经批准网络 0；遥测 0；Secret 明文进日志/DB/Backup/Bundle 0；安装/更新/恢复部分提交 0；卸载误删 0；未验证 Artifact 执行 0；Manifest 签名失败仍安装 0；Checksum 失败仍安装 0；Migration 失败仍切换 0；Health 失败仍报成功 0；更新改项目锁/规范 0；Web XSS 0；CSRF 绕过 0；UI 与 API 契约不一致 0；READY Release Artifact 可复现 100%；Fresh/Upgrade/Rollback/BackupRestore/Uninstall/Portable 验收通过；S0–S12 回归无退化。

## 14. 性能预算（§41 记录项）

Installer 启动/安装时间、Setup 时间、Runtime 启动、API Readiness、Web 首屏、Dashboard/列表/Search/Audit/Evaluation 加载、Operation 更新频率、Backup/Restore/Update 本地切换时间、MCP 启动、峰值/空闲内存、安装包/Portable 包大小、DB 与日志增长；优化不得关闭安全校验、DB Integrity、Citation、Update 签名、Backup，不得一次性全量加载业务数据。

## 15. 正式 Release 策略（§44）

- 候选版本 AES Lab `1.0.0`；检查包版本/既有 Tag/SemVer/Migration Range/Breaking/License/Artifact/安装/升级/回滚测试。
- 区分 DEVELOPMENT_BUILD / RELEASE_CANDIDATE / STABLE_RELEASE；先生成 RC → 完成安装/升级/回滚/恢复验收 → 无 BLOCKER 后生成本地 STABLE Artifact；真实平台签名未完成时标记签名状态；未真实验证平台不标记完整支持。
- 本地 Artifact 存受控 `dist/`（默认不提交大二进制）；创建本地 Tag 不等于允许推送；不调用 GitHub CLI 发布；不上传安装包；不推送 `v1.0.0`。

## 16. 审查冻结窗口

实现→首次完整验收→Commit `feat(s13): local installation web ui update and release`→记录 Git/Tree→冻结窗口（禁写主工作区/REVIEW/格式化/缓存/JUnit/构建文件/安装包/子 Agent/修改真实 AES 安装/Commit/Tag/上传发布）→副本审查（git archive + 环境重定向，不执行前端构建与安装）→`verify_isolation`→退出→修复（如有）→复审→再次 `verify_isolation`→最终全量验收→生成 S13-RESULT/S13-REVIEW、reports/releases/V1.0.0-RELEASE-REPORT/COMPATIBILITY/INSTALLATION-ACCEPTANCE→提交报告 Commit→本地 Release Candidate/STABLE Artifact（受控 dist/）→Tag `aes-s13-accepted`（如确定 1.0.0 再加本地 `v1.0.0`）→验证指向与干净→不推送任何 Tag、不创建远程 Release、不上传安装包。

## 17. 阶段完成步骤

1. 首次完整验收（§43 命令全执行）。
2. 提交待审查实现 Commit；记录 Git/Tree。
3. 冻结窗口 + 只读副本 + 副本审查 + `verify_isolation`；修复/复审（如有 BLOCKER）。
4. 最终全量验收；S0–S12 无退化。
5. 生成 S13-RESULT.md、S13-REVIEW.md、reports/releases/V1.0.0-* 三份文档。
6. 生成本地 Release Candidate → 验证安装/升级/回滚/恢复/卸载 → 最终本地 Release Artifact（dist/）。
7. 提交报告 Commit；Tag `aes-s13-accepted`（及本地 `v1.0.0`）；验证指向与工作区干净。
8. 不推送任何 Tag、不创建远程 Release、不上传安装包；向用户报告并询问是否批准远程推送与公开发行。
