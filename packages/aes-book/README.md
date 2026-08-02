# aes-book

Book Kernel：`ai-agent-book` 镜像、快照、Markdown AST 编译、Source Block、实验链接解析。

## S2 已交付能力（来源镜像与来源治理）

* Source Adapter 抽象（Git / 本地 Git Fixture；本地目录、文档、网页来源的扩展边界）；
* 不可变 Git 快照：Commit 固定、SHA 校验、内容哈希、文件清单、幂等同步、禁止覆盖、
  激活指针、切换与回滚、原子写入与中断恢复；
* `ai-agent-book` 来源策略：`book/` 中文权威正文、翻译隔离、实验数量动态发现、
  `docs/EXPERIMENT_STATUS.md` 单独登记、状态字段分离、外部仓库只登记不自动克隆；
* License Manifest：已知许可证识别、未知/缺失一律 `REVIEW_REQUIRED`、不打包；
* Source Diff：文件增/改/删/重命名、路径与内容哈希变化、License、状态文件、
  外部仓库引用变化（模型可被 S3+ 阶段消费）；
* 来源治理状态机与结构化错误（DISCOVERED → READY / REVIEW_REQUIRED / FAILED）；
* 安全边界：URL/路径校验、目录穿越与符号链接逃逸防护、子模块不初始化、Hooks 不执行、
  不执行仓库脚本、超时、磁盘不足检测、失败清理。

Book Compiler（Markdown AST → Source Block）按最终方案在 S3 交付。

## S3 已交付能力（Book Compiler）

* Markdown AST 编译流水线（markdown-it-py：CommonMark + GFM 表格/任务列表/脚注/
  Front Matter/数学公式；正则不承担主解析）；
* Source File 分类（13 类，可追溯依据）；
* 21 类 Source Block（冻结 14 + ADR-0002 扩展），表格/代码/列表结构不扁平化；
* 双 ID：`snapshot_block_id`（冻结 `AAB:<commit>:<file>:<heading-hash>:<ordinal>`）
  与 `logical_block_id`（ADR-0002，跨快照内容对齐）；
* Source Location：行/列/AST 路径/标题路径/前后兄弟/父节点/双内容哈希；
* 标题层级（级别跳跃/重复/无标题文档不丢内容）、代码块完整性、表格行列对齐、
  图片/链接/资源安全解析（不下载、防穿越）、外部仓库引用识别；
* 实验结构识别（注解级，不判断成败）；
* 编译状态机（PENDING→COMPILED/PARTIAL/REVIEW_REQUIRED/FAILED）、原子持久化、
  失败回滚、幂等与可复现输出哈希；
* 基于 S2 Source Diff 的增量编译（未变化文件复用、重命名/删除映射）；
* `aes book compile/inspect/inspect-block/validate/diff/status` CLI（Terminal/JSON）。
