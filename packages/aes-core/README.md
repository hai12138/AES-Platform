# aes-core

基础层（S1 已实现）：

* `aes_core.config`：分层配置（DEFAULT < USER < PROJECT < ENV），不静默覆盖；
* `aes_core.errors`：统一错误模型，REVIEW_REQUIRED 与确定性失败分离；
* `aes_core.logging`：JSON 结构化日志、上下文 trace_id、敏感字段脱敏；
* `aes_core.events`：本地事件总线（订阅/发布、错误隔离）；
* `aes_core.plugins`：插件发现（可信目录 + 入口点）与生命周期；
* `aes_core.providers`：Embedding/Reranker/Extraction/SemanticReview 接口与注册表；
* `aes_core.paths`：路径规范化与目录穿越防护；
* `aes_core.fs`：文件事务（原子写入、提交、回滚）；
* `aes_core.versioning`：版本常量与存储版本兼容检查。
