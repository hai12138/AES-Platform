# aes-storage

基础层（S1 已实现 SQLite 事实来源与迁移基础）：

* `create_engine` / `open_storage`：SQLite 引擎（WAL、外键、busy_timeout）与存储版本校验；
* `aes_storage.migrate`：Alembic 升级/降级/当前版本；
* `aes_storage.models`：S1 基础表 storage_metadata、system_config；
* `aes_storage.backup`：SQLite 备份、哈希校验、恢复（失败回滚）；
* `aes_storage.config_store`：运行时配置持久化（显式写入）。

* `fts5_available`：SQLite FTS5 可用性基础（S1 交付；建/查/删虚拟表探测）。

全文索引维护与检索功能随 S7 阶段接入；LanceDB 派生索引亦在 S7 阶段接入。
