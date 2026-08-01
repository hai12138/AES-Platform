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
