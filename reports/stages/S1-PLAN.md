# S1 阶段实施计划：核心运行时和本地存储

文档状态：IMPLEMENTATION PLAN（S1）  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、15 节；
`docs/architecture/` 全部设计文档；`MILESTONES.md` S1 节；`AGENTS.md`
执行人：AES Lab 主开发 Agent（root）  
基线：S0 Commit `c09cd35` / Tag `aes-s0-accepted`（已验收，冻结契约不可未经 ADR 修改）

## 1. 阶段目标

S1 实现最终产品的运行时内核与本地存储基础，全部直接进入最终产品：

1. 核心配置系统及配置优先级（默认 < 用户 < 项目 < 环境变量）；
2. SQLite 本地事实存储（SQLAlchemy 2 + 存储版本管理）；
3. Alembic 数据迁移（可升级、可降级、可重复执行）；
4. 插件发现与注册基础设施（可信目录 + 入口点）；
5. Provider 接口与生命周期（Embedding/Reranker/Extraction/SemanticReview）；
6. 文件事务（原子写入、提交、回滚）；
7. 备份与恢复（SQLite 备份 + 哈希校验 + 恢复演练）；
8. 路径规范化和目录穿越防护；
9. 统一错误模型（REVIEW_REQUIRED 与确定性失败分离）；
10. 结构化日志（JSON、上下文、敏感字段脱敏）；
11. 本地事件机制（订阅/发布、错误隔离）；
12. 版本兼容和存储版本管理；
13. Windows、Linux、macOS 兼容基础（路径语义、环境解析）。
14. SQLite FTS5 基础（可用性探测与基础建表能力；全文检索功能按最终架构留待 S7 混合检索阶段）。

## 2. 范围边界

* 只执行 S1；不实现 S2 及之后的业务能力（来源镜像、Book Compiler、知识、证据、规范、实验等）；
* 允许为最终架构预留正式接口（Provider 接口、插件接口、事件、存储 API），不得使用临时/假实现；
* 不修改任何已冻结的 21 个公共 Schema；如确需修改，按 ADR 流程并做兼容性分析；
* 存储层只建 S1 基础表（storage_metadata、system_config），业务表随各阶段迁移加入。

## 3. 环境事实（记录，不作为产品缺陷）

* 本机默认 uv 缓存目录（`C:\Users\董志海\AppData\Local\uv\cache`）存在权限限制（os error 183）；
* 开发/验收命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'` 变通执行；
* 该问题在开发文档（`docs/development/environment.md`）中说明：uv 缓存目录可通过环境变量配置；
* 产品代码不得硬编码本机临时路径；`cache.dir` 仅在用户配置中可选项，默认由平台解析。

## 4. 需求追踪矩阵（需求 → 模块 → 公共接口 → 测试 → 验收项）

| # | 需求（MILESTONES S1 / 基线） | 模块 | 公共接口 | 测试 | 验收项 |
| --- | --- | --- | --- | --- | --- |
| R1 | 配置分层与优先级 | aes-core | `RuntimeConfig`、`ConfigLayer`、`UserConfigStore` | tests/unit/test_config.py、tests/integration/test_config_store.py、tests/security/test_config_security.py | 配置层级正确、不静默覆盖 |
| R2 | SQLite 事实存储 | aes-storage | `create_engine`（含 PRAGMA 与 WAL）、`session_factory`、`open_storage`（版本校验） | tests/integration/test_engine.py | 事务回滚正确 |
| R3 | Alembic 迁移 | aes-storage | `upgrade_to_head`、`downgrade_to_base`、`current_revision`（迁移前自动备份） | tests/integration/test_migrations.py | 迁移可执行、可回滚、幂等、迁移前备份 |
| R4 | 插件发现与注册 | aes-core | `discover_plugins`、`PluginRegistry`、`PluginMetadata` | tests/unit/test_plugins.py | 插件生命周期正确、冲突拒绝 |
| R5 | Provider 接口与生命周期 | aes-core | `EmbeddingProvider`、`RerankerProvider`、`ExtractionModelProvider`、`SemanticReviewProvider`、`ProviderRegistry` | tests/unit/test_providers.py、tests/integration/test_provider_lifecycle.py | 模型不可用可降级 |
| R6 | 文件事务 | aes-core | `AtomicFileWriter`、`FileTransaction` | tests/unit/test_atomic_fs.py | 事务回滚正确 |
| R7 | 备份与恢复 | aes-storage | `BackupManager` | tests/integration/test_backup.py | 备份校验、恢复、回滚 |
| R8 | 路径安全 | aes-core | `resolve_within_root`、`safe_join`、`is_within_root` | tests/unit/test_paths.py、tests/security/test_path_security.py、tests/cross-platform/test_cross_platform.py | 越界访问被拒绝 |
| R9 | 统一错误模型 | aes-core | `AesError` 层级、`ErrorCode`、`ReviewRequiredError` | tests/unit/test_errors.py | REVIEW_REQUIRED 与确定性失败分离 |
| R10 | 结构化日志 | aes-core | `configure_logging`、`StructuredLogger`、脱敏 | tests/unit/test_logging.py | 日志结构化、敏感字段脱敏 |
| R11 | 本地事件机制 | aes-core | `EventBus`、`Event` | tests/unit/test_events.py | 错误隔离、幂等订阅 |
| R12 | 版本兼容与存储版本 | aes-core + aes-storage | `check_storage_compatibility`、`STORAGE_SCHEMA_VERSION` | tests/unit/test_versioning.py、tests/integration/test_engine.py | 新旧版本拒绝/兼容明确 |
| R13 | 跨平台基础 | aes-core | 路径/环境解析 API | tests/cross-platform/test_cross_platform.py | 三平台路径语义一致 |
| R14 | S0 契约无退化 | 全仓库 | — | tests/contract（S0 全部回归）+ 5 个 validate-* | 退出码 0 |
| R15 | SQLite FTS5 基础（MILESTONES S1 交付项） | aes-storage | `fts5_available(engine)` | tests/integration/test_engine.py | FTS5 可用性探测通过；索引维护与检索属 S7 |

## 5. 数据表与迁移设计

### 5.1 S1 数据表（Alembic 0001_initial）

| 表 | 列 | 说明 |
| --- | --- | --- |
| `storage_metadata` | key (PK), value, updated_at | 存储版本/创建信息；`schema_version=1` |
| `system_config` | key (PK), value, scope, updated_at | 运行时配置持久化（显式 set，不静默覆盖） |
| `alembic_version` | version_num (PK) | Alembic 管理 |

业务表（来源、块、知识、证据、规范、实验、项目等）分别随 S2—S12 阶段迁移加入，不在 S1 预建。
FTS5 在 S1 仅建立可用性基础（`fts5_available` 探测虚拟表建/查/删），不建立业务全文索引（S7）。

### 5.2 迁移设计

* 脚本位置：`packages/aes-storage/src/aes_storage/migrations/versions/`；
* `upgrade_to_head`：升到最新；`downgrade_to_base`：回到底（删除 S1 表）；
* 迁移前自动备份：数据库文件已存在时先由 `BackupManager` 备份到 `<db 父目录>/backups`（label=pre-migration）；
  备份失败则阻断迁移（不冒险在无保护状态下变更数据）；全新数据库无文件可备份，直接执行；
* 幂等：重复 upgrade 无副作用；upgrade→downgrade→upgrade 往返一致；
* 存储版本不匹配策略：`actual < min_supported` → 需要升级（阻断并提示）；
  `actual > current` → 数据库太新，拒绝打开（防止降级破坏数据）。

## 6. 公共接口与失败回滚设计

### 6.1 配置

* `ConfigLayer`（DEFAULT < USER < PROJECT < ENV）覆盖顺序固定；
* 环境变量前缀 `AES_`，`AES_STORAGE_PATH` → `storage.path`；
* `UserConfigStore.set/save` 走文件事务并先备份，禁止静默覆盖；
* 失败回滚：写入失败时保留原文件与备份，配置对象仍使用内存快照。

### 6.2 文件事务

* `AtomicFileWriter`：同目录临时文件 → 写入+fsync → `os.replace` 原子替换；
  异常时删除临时文件，原文件不变；
* `FileTransaction`：多文件提交中任一步失败，已替换文件从备份还原；
* 回滚失败返回 `FILE_ROLLBACK_FAILED`，并保留备份供人工恢复。

### 6.3 备份恢复

* `BackupManager.create_backup`：SQLite backup API 生成快照 + sha256 清单；
* `verify`：哈希比对 + `PRAGMA integrity_check`；
* `restore`：先备份当前库，再原子替换，恢复后校验；
* 恢复失败自动回滚到恢复前状态。

### 6.4 插件与 Provider

* 插件激活失败：已激活插件先停用，注册表保持可用，报 `PLUGIN_ACTIVATION_FAILED`；
* Provider 未配置：`available()` 为 False，调用返回 `PROVIDER_UNAVAILABLE`（确定性降级），
  语义审查等意见类结果不伪装成确定性失败。

## 7. 测试计划

| 套件 | 覆盖 |
| --- | --- |
| tests/unit | 配置、错误、日志、事件、插件、Provider、路径、版本、原子文件 |
| tests/integration | 引擎、迁移升级/降级、备份恢复、配置存储、Provider 生命周期 |
| tests/contract | S0 全量回归 + S1 公共接口契约（版本常量、迁移一致性） |
| tests/security | 路径穿越、符号链接逃逸、配置静默覆盖、日志脱敏 |
| tests/cross-platform | 路径语义、环境变量解析（Windows/POSIX 双语义） |
| tests/acceptance | S1 端到端验收流（配置→存储→迁移→事件→Provider→备份恢复） |

## 8. 验收命令（全部要求退出码 0）

```bash
uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/acceptance
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

说明：MILESTONES S1 节定义验收标准（无显式命令清单），本计划按 S0 既有命令面扩展并记录于 S1-RESULT。

## 9. 风险与对策

| 风险 | 对策 |
| --- | --- |
| 新依赖引入（SQLAlchemy/Alembic/Pydantic） | uv.lock 锁定；验收前完整 uv sync |
| Windows 文件替换/fsync 差异 | 原子替换用 os.replace；目录 fsync 尽力而为（平台差异测试覆盖） |
| 符号链接测试在 Windows 受限 | 用 skipif 处理权限受限场景，保留 POSIX 路径语义测试 |
| 冻结契约被误改 | 本阶段不改 21 个 Schema；validate-schemas 回归强制 |
| 子代理消息投递不稳定 | 独立审查以任务书文件 + 完整上下文方式执行并记录 |
