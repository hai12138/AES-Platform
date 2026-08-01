# S1 阶段结果：核心运行时和本地存储

文档状态：S1 RESULT  
阶段：S1 核心运行时和本地存储  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、15 节；`MILESTONES.md` S1 节；`AGENTS.md`  
执行人：AES Lab 主开发 Agent（root）  
基线：S0 Commit `c09cd35` / Tag `aes-s0-accepted`（已验收，冻结契约未修改）  
日期：2026-08-02

## 1. 目标

按最终方案与 MILESTONES S1，实现最终产品的运行时内核与本地存储基础，全部直接进入最终产品：

1. 核心配置系统及配置优先级（DEFAULT < USER < PROJECT < ENV）；
2. SQLite 本地事实存储（SQLAlchemy 2 + 存储版本管理 + FTS5 可用性基础）；
3. Alembic 数据迁移（可升级、可降级、可重复执行、迁移前自动备份）；
4. 插件发现与注册基础设施（可信目录 + 入口点）；
5. Provider 接口与生命周期（Embedding / Reranker / Extraction / SemanticReview）；
6. 文件事务（原子写入、提交、回滚，含新增文件与移动后失败场景）；
7. 备份与恢复（SQLite 备份 + 哈希校验 + 完整性检查 + 失败回滚）；
8. 路径规范化和目录穿越防护（含符号链接逃逸防护）；
9. 统一错误模型（REVIEW_REQUIRED 与确定性失败分离）；
10. 结构化日志（JSON、trace_id、敏感字段脱敏）；
11. 本地事件机制（订阅/发布、错误隔离）；
12. 版本兼容和存储版本管理；
13. Windows、Linux、macOS 兼容基础（路径语义、环境解析、sqlite URL 分隔符）。

## 2. 完成内容

### 2.1 aes-core（核心运行时）

```text
packages/aes-core/src/aes_core/
├── config/      分层配置：ConfigLayer 优先级、RuntimeConfig 深合并、
│                ConfigSchema（pydantic v2）、UserConfigStore（原子持久化、
│                禁止静默覆盖、<aes_home> 默认路径解析）
├── errors/      统一错误模型：ErrorCode（31 个）/ ErrorCategory、
│                AesError 层级、StorageVersionError、ReviewRequiredError
├── logging/     JSON 结构化日志、trace_id ContextVar、敏感字段脱敏
├── events/      本地事件总线：订阅/发布、once、错误隔离、线程安全
├── plugins/     插件元数据、发现（可信目录 + entry_points）、注册表、
│                激活失败整体回滚
├── providers/   Embedding/Reranker/Extraction/SemanticReview 接口、
│                ProviderRegistry 生命周期、SemanticReview 意见模型
├── paths/       路径规范化、resolve_within_root（穿越与符号链接逃逸防护）、
│                safe_join、is_safe_relative（分隔符无关）
├── fs/          AtomicFileWriter（同目录临时文件 + fsync + os.replace）、
│                FileTransaction（多文件提交/回滚）
└── versioning/  AES_LAB_VERSION、STORAGE_SCHEMA_VERSION、兼容检查
```

### 2.2 aes-storage（本地存储）

```text
packages/aes-storage/src/aes_storage/
├── engine.py        build_sqlite_url（跨平台分隔符）、create_engine（WAL、
│                    外键、busy_timeout、sqlite3 datetime 适配器）、
│                    is_initialized / read_schema_version、open_storage（版本校验）、
│                    fts5_available（FTS5 可用性探测）
├── migrate.py       Alembic 升级/降级/当前版本；迁移前自动备份（失败阻断迁移）
├── backup.py        BackupManager：SQLite backup API 快照、sha256 清单、
│                    PRAGMA integrity_check 校验、恢复（预恢复副本 + 失败回滚）
├── config_store.py  ConfigStore：system_config 显式读写（无静默覆盖）
├── models/          Base、StorageMetadata、SystemConfig
└── migrations/      Alembic env.py + versions/0001_initial.py
```

### 2.3 数据表与迁移

0001_initial 创建 `storage_metadata`（schema_version、aes_version）、`system_config`；
`alembic_version` 由 Alembic 管理。业务表随 S2—S12 各阶段迁移加入。

### 2.4 测试

```text
tests/unit/          配置优先级、错误模型、日志脱敏、事件、插件、Provider、
                     路径、版本、原子文件（含回滚回归）
tests/integration/   引擎 pragma/版本/回滚、迁移升级/降级/幂等/迁移前备份、
                     备份校验/恢复/损坏拒绝、配置存储、Provider 生命周期
tests/contract/      S0 38 项全量回归 + S1 公共接口契约 6 项（版本常量、
                     配置层级、错误码稳定性、REVIEW_REQUIRED、sqlite URL）
tests/security/      路径穿越、符号链接逃逸、配置静默覆盖、凭据脱敏
tests/cross-platform/ 分隔符无关路径语义、AES_HOME/AES_* 环境解析、sqlite URL
tests/acceptance/    S1 端到端验收流（配置→存储→迁移→事件→Provider→备份恢复）
```

## 3. 环境事实记录（非产品缺陷）

* 本机默认 uv 缓存目录（`C:\Users\董志海\AppData\Local\uv\cache`）存在权限限制（os error 183）；
* 开发/验收命令统一使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；
* 该问题记录于 `docs/development/environment.md`；uv 缓存目录支持环境变量配置；
* 产品代码未硬编码任何本机临时路径（已机器扫描确认）；
* 产品配置提供可选的 `cache_dir` 键，默认由平台解析。

## 4. 文件清单

```text
packages/aes-core/        pyproject.toml、README.md、src/aes_core/（9 个子模块）
packages/aes-storage/     pyproject.toml、README.md、src/aes_storage/（5 个模块 + models + migrations）
pyproject.toml / uv.lock  workspace 成员与依赖更新（aes-core、aes-storage 入栈）
docs/development/         README.md、environment.md（uv 缓存环境说明）
tests/                    conftest.py + 24 个测试文件（unit 9 / integration 5 / contract 2 / security 2 / cross-platform 1 / acceptance 1）
reports/stages/           S1-PLAN.md、S1-REVIEW-TASK.md、S1-RESULT.md、S1-REVIEW.md
```

`tests/contract/conftest.py` 的 `repo_root` fixture 上移至根级 `tests/conftest.py`（等价重构，非契约变化）。

## 5. Schema 变化

无。S0 冻结的 21 个公共 Schema 与正/反示例、`registry/architecture/`、`docs/adr/`、
`docs/architecture/`、`MILESTONES.md`、`AGENTS.md` 自 Commit `c09cd35` 起零改动（机器核对）。

## 6. 数据迁移

* 首次建立 Alembic 迁移（revision `0001`）；
* 升级（upgrade_to_head）、降级（downgrade_to_base）、往返、幂等均有测试；
* 迁移前自动备份（BackupManager），备份失败阻断迁移；
* 存储版本策略：actual < min_supported → 要求升级；actual > current → 拒绝打开（防降级破坏）。

## 7. 测试命令与结果（最终状态）

| 命令 | 结果 |
| --- | --- |
| `uv sync` | 退出码 0（32 packages resolved/checked） |
| `uv run pytest tests/unit` | 退出码 0，50 passed |
| `uv run pytest tests/integration` | 退出码 0，24 passed |
| `uv run pytest tests/contract` | 退出码 0，44 passed（S0 38 + S1 6） |
| `uv run pytest tests/security` | 退出码 0，7 passed，2 skipped |
| `uv run pytest tests/cross-platform` | 退出码 0，6 passed |
| `uv run pytest tests/acceptance` | 退出码 0，1 passed |
| `uv run aes-dev validate-schemas` | 退出码 0 |
| `uv run aes-dev validate-doc-links` | 退出码 0 |
| `uv run aes-dev validate-architecture` | 退出码 0 |
| `uv run aes-dev validate-milestones` | 退出码 0 |
| `uv run aes-dev validate-traceability-model` | 退出码 0 |

合计：132 passed，2 skipped，0 失败。

2 个 skip 为符号链接用例（Windows 需管理员/开发者模式权限，WinError 1314）；
符号链接逃逸代码路径已在 POSIX 语义测试与跨平台用例覆盖，属环境限制而非产品缺陷。

## 8. 性能指标

* 全测试套件：132 passed in 2.27s；
* `uv sync`：约 3ms（缓存命中）；
* 5 个 `aes-dev` 校验器：各约 0.5–1s。

## 9. 安全检查

* 路径越界（`..`、绝对路径、Windows 分隔符变体）全部拒绝；
* 符号链接逃逸防护（resolve + 根内检查）；
* 配置写入原子化 + 原文件备份，禁止静默覆盖（内存 set 不落盘，显式 persist 才写）；
* 日志与配置快照对 api_key/secret/token/password/credential 脱敏；
* Provider API Key 以 `api_key_ref` 引用为主，禁止字面量密钥进配置模型；
* 迁移前自动备份，备份失败阻断迁移；
* 备份恢复前校验 sha256 + integrity_check，恢复前保存预恢复副本。

## 10. 跨平台检查

* `build_sqlite_url` 统一前向斜杠（Windows/POSIX 一致）；
* 路径安全 API 分隔符无关（`/` 与 `\` 等价处理）；
* `AES_HOME` / `AES_*` 环境变量解析跨平台；
* 目录 fsync 尽力而为（Windows 拒绝打开目录时降级，不报错）；
* 符号链接测试在无权限平台正确 skip；
* 本机 Windows 全量验收通过；Linux/macOS 语义由 cross-platform 用例覆盖，S13 三平台实机验收。

## 11. 已知风险

1. sqlite3 datetime 适配器已在 engine 导入时注册（模块级），全局生效且幂等；多引擎并存时行为一致；
2. `StorageHandle.session()` 成功即提交、异常即回滚，调用方自管事务时需使用 session_factory；
3. `PluginContext.services` 默认值为 None 后经 `__post_init__` 归一为 `{}`（类型标注待收紧）；
4. FTS5 探测创建/删除临时虚拟表，属 S1 基础验证；FTS5 索引维护与检索在 S7 交付。

## 12. 技术债

* 无阻断性技术债。审查期建议项（见 S1-REVIEW.md）均为后续阶段改进点。

## 13. 与最终架构偏差

无偏差。配置层级、SQLite 事实来源、Alembic 迁移、Provider 可选原则、REVIEW_REQUIRED 语义、
路径白名单、模型可选降级均与最终架构一致；未提前实现 S2+ 业务能力。

## 14. 下一阶段前置条件

* S1 全部验收命令退出码 0；
* 独立只读审查无阻断问题（S1-REVIEW.md）；
* 用户明确同意进入 S2。
