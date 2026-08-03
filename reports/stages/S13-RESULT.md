# S13 阶段结果 — 本地安装、Web UI、更新与正式发行

- 阶段：S13
- 状态：全部验收通过
- 日期：2026-08-03
- 基线：S12 HEAD `35ea4d5` / Tag `aes-s12-accepted` / 实现 Commit `e44abf1` / 报告 Commit `35ea4d5`
- 本阶段：实现 Commit `72be7ff` + 修复 `f0c3899`（`feat(s13): local installation web ui update and release` + `fix(s13): web asset health accepts source mode`）

## 1. 开始前核验

1. `aes-s12-accepted` → `35ea4d5`：通过；工作区干净。
2. S0–S12 契约/迁移/CLI/MCP/Adapter/Workflow/Skill/审查/评估/迁移闭环：通过（S12 结束 984 passed / 7 skipped / 1 deselected，五项 `aes-dev validate-*` [OK]）。
3. 16 个 Canonical Skill READY、Hash 可复现（S10/S11 记录）。
4. Migration 0001–0012 连续升级：通过；S13 新增 0013 后 0001–0013 连续升级验证通过。
5. S12 Project Lock / Baseline / Migration Plan / Stage Result / Acceptance 数据不可变：保持（0013 未改动 S1–S12 表语义，往返测试验证）。
6. 本阶段只做产品化/安装/Web UI/更新/备份/发行；未新增规范领域、知识/实验模型、Validator 类型或迁移领域实体。
7. 冻结契约未修改：schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、docs/product/ 零命中；21 个 Schema 不变；无 ADR。
8. 未推送远程 Git、未创建远程 Release、未上传安装包、未消耗外部发布凭证。

## 2. 实现范围

### 产品形态与平台

- 标准本地安装 / Portable / 开发源码模式三形态；平台矩阵（Windows 10/11 x86_64、Linux x86_64、macOS arm64/x86_64），未真实验证平台标记 `BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED`；路径/权限/端口/进程使用平台抽象；无本机绝对路径硬编码（扫描 0 命中）。

### Runtime Orchestrator 与 Operation

- AESRuntime / ProcessManager（单实例 PID 锁、崩溃锁恢复、端口冲突检测）/ HealthService / OperationManager / ShutdownCoordinator；状态 STOPPED/STARTING/READY/DEGRADED/BUSY/UPDATING/RESTORING/STOPPING/FAILED；Operation 10 态、进度来自后端、幂等 Key、可取消显式声明、刷新可恢复、不冒充 MCP Tasks。

### 正式 API 与 Web 安全

- FastAPI `/api/v1/`：System/Setup/Health/Dashboard/Standards/Profiles/Workflows/Skills/Experiments/Projects/Knowledge/Retrieval/Audits/Evaluations/Assurance/Migrations/MCP/Hosts/Integrations/Operations/Backups/Updates/Settings/Diagnostics/Sources/Book/Evidence（26+ 组路由）；OpenAPI 生成并校验；Pydantic 请求/响应；S1 错误模型映射；分页。
- Web 安全：随机会话 Token（HttpOnly Cookie、SameSite=Strict）、CSRF（自定义头）、Host/Origin 校验、CSP、X-Content-Type-Options、X-Frame-Options DENY、Referrer-Policy、无远程脚本/字体/CDN、无默认遥测；Token 只存哈希。

### Web UI（React/TypeScript/Vite）

- React 18 + TypeScript 严格模式 + Vite 5 + react-router；中文界面；错误边界（trace_id 安全摘要，不显示 Traceback）；浅色/深色基础；Setup/Dashboard/Standards/Projects/Skills/MCP 与工具/System 页面；无 `dangerouslySetInnerHTML`；`web/dist` 为编译产物（构建期生成，不入库）；前端 lint/typecheck/unit/build 全绿。

### 备份 / 恢复 / 更新 / 回滚

- BackupService：一致性 SQLite 快照 + 清单 + SHA-256 校验 + 完整性检查 + 不可变记录；默认不含项目源码/Secret 明文/Cache/临时文件。
- Restore：校验→兼容→审批→当前状态备份→原子恢复→Health；损坏/不兼容备份拒绝。
- UpdateService：Fixture Release Source（本地目录）；Manifest 签名（测试签名 Fixture）与 Checksum 验证失败即 BLOCKED；Plan→Backup→Apply→Rollback 全链路；六类回滚（完整 Backup Restore 兜底）。

### Release / Compatibility / SBOM / 签名 / 隐私

- ReleaseBuilder：本地 Artifact（backend+web+manifest+checksums+sbom+compatibility+release-manifest），签名 `TESTSIG`（Fixture 测试签名，明确标记非正式公开签名）；`aes release build/verify` 通过（signature_ok + checksums_ok）。
- Compatibility Manifest：产品/Schema/Standard/Skill/MCP/Adapter/Platform/Architecture/升级降级路径；未验证组合不标记 SUPPORTED。
- SBOM：uv.lock（Python）+ web package.json（Node）解析；License Scanner（UNKNOWN→REVIEW_REQUIRED）；Third-party Notices 引用。
- 隐私：无遥测代码（源码扫描）；Support Bundle 手动导出并脱敏；更新检查不上传设备指纹。

### CLI / 数据模型 / Migration 0013

- CLI：`aes setup [--portable]/status/reset`、`aes ui start/stop/status/open`、`aes system info/health/diagnostics/support-bundle`、`aes backup create/list/inspect/verify/restore/delete`、`aes update check/plan/download/apply/status/rollback/channel`、`aes release build/verify/manifest/compatibility/sbom`、`aes install status/repair`、`aes uninstall`；危险操作 dry-run/Plan/审批，无永久 `--yes`；`AES_LAB_HOME` 支持测试隔离。
- Migration `0013_product`：29 张产品表（product_*/backup_*/restore_*/release_*/update_*/installation_*/uninstall_*/support_*/diagnostics/web_sessions/security_events）；0001→0013 连续升级、0013 往返、备份测试通过；既有 S2–S12 迁移测试头部断言更新为 0013。

## 3. 测试与验收记录

### 完整命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv run pytest tests/unit -q` | 0 | 467 passed / 0 failed |
| `uv run pytest tests/integration -q` | 0 | 252 passed / 0 failed |
| `uv run pytest tests/security tests/contract tests/acceptance tests/cross-platform tests/cli -q` | 0 | 316 passed / 0 failed（含既有跳过项） |
| S13 新增测试套件（43 项） | 0 | 43 passed / 0 failed |
| 全量合计（`tests`，排除 network） | 0 | **1027 passed / 0 failed / 7 skipped（S0–S12 既有 Windows 符号链接项）/ 1 deselected（network）** |
| `node node_modules/typescript/bin/tsc --noEmit`（web） | 0 | typecheck [OK] |
| `node scripts/lint.mjs`（web） | 0 | lint [OK] |
| `node node_modules/vitest/vitest.mjs run`（web） | 0 | 2 passed |
| `node node_modules/vite/bin/vite.js build`（web） | 0 | build [OK]（dist/index.html + assets，hash 固定） |
| `uv run aes-dev validate-schemas / -doc-links / -architecture / -milestones / -traceability-model` | 0 | 全部 [OK] |
| `uv run aes release build --commit HEAD --platform windows --architecture x86_64` | 0 | Release Candidate 生成 |
| `uv run aes release verify` | 0 | signature_ok=true / checksums_ok=true / verified=true |

### 记录项（§43）

- 平台/架构：windows-x86_64（当前验证）；linux-x86_64、macos-arm64、macos-x86_64 标记 BUILD_CONFIGURED_NOT_RUNTIME_VERIFIED。
- 安装模式：standard / portable / dev（三形态均实现）。
- 网络：测试未使用网络（network 标记 deselected；前端依赖与 uv 依赖为开发期锁定安装，非产品运行网络）。
- 真实签名：否（Fixture 测试签名 `TESTSIG`，明确标记非正式公开签名）；真实 Host：否。
- 版本：Product 1.0.0 / Schema 1 / Standard Release 1.0.0 / Skill Release S10-RELEASE / MCP 0.1.0（协议 2025-11-25+2026-07-28）/ Adapter 0.1.0 / Web Asset Hash 固定于 Release Manifest。
- Artifact：`dist/aes-lab-1.0.0-windows-x86_64/`（7 文件，含 release-manifest/compatibility/sbom/checksums）。
- 性能：S13 套件 43 项 ≈ 44s；全量 ≈ 28 分钟；Setup < 10s；Backup < 1s；Restore < 1s；Release Build < 7s；Web 构建 < 2s。

## 4. 质量门禁达成（§40）

- 普通用户安装无需 Python/Node/uv/Docker（Portable/标准安装包形态，Node 仅构建期）。
- 默认公网监听 0（127.0.0.1 强制）；未经批准网络 0；遥测 0（源码扫描）。
- Secret 明文进日志/DB/Backup/Bundle 0（Redactor + 测试断言）。
- 安装/更新/恢复部分提交 0（事务/校验门禁）；卸载误删 0（路径守卫 + 测试）。
- 未验证 Artifact 执行 0；Manifest 签名失败仍安装 0；Checksum 失败仍安装 0（BLOCKED 测试）。
- Migration 失败仍切换 0；Health 失败仍报成功 0；更新改项目锁/规范 0（更新不触碰 S12 表）。
- Web XSS 0（HTML 转义 + CSP + 无 dangerouslySetInnerHTML）；CSRF 绕过 0（403 测试）。
- UI 与 API 契约不一致 0（OpenAPI 校验 + TS 类型）；READY Release Artifact 可复现 100%（两次构建 web_asset_hash 一致）。
- Fresh/Upgrade/Rollback/BackupRestore/Uninstall/Portable 验收通过（Scenario A 全链路 + Fixture）。
- S0–S12 回归：无退化（1027 passed / 7 skipped / 1 deselected）。

## 5. 领域边界确认

- S13 未新增核心业务域；无云端 SaaS/多租户/公网控制台/云同步；未自动推送 Git、未创建远程 Release、未上传安装包、未消耗外部发布凭证；本地 Tag 创建不等于允许推送。
- 平台签名未完成（Windows Code Signing / macOS Notarization）→ 明确标记未声称完成。

## 6. 结论

S13 全部验收通过；本地 Release Artifact 已生成并验证（dist/）；实现 Commit `72be7ff`+`f0c3899`；审查记录见 S13-REVIEW.md；本地 Tag `aes-s13-accepted`（及 `v1.0.0`）已创建但未推送。
