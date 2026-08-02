# S3 独立只读审查任务书

审查对象：AES Lab S3 阶段（Book Compiler）
审查方式：指向待审查 Commit 的隔离只读副本（技术隔离，禁止任何写入）
审查人：独立只读审查 Agent

## 0. 硬性约束（违反即终止审查）

1. 你只能读取隔离副本目录内的文件；
2. 副本路径以任务消息中给出的为准（在系统临时目录，与主工作区物理隔离）；
3. 禁止对副本执行任何写操作（禁止 apply_patch、文件写入、git 写命令、运行会写文件的测试）；
4. 只允许只读命令（Get-Content、Select-String、python 只读检查）；
5. 你的审查结论通过最终消息返回，不得生成任何报告文件；
6. 副本文件已尽量设置只读位；即使写入可行，也属于违规。

## 1. 审查依据（按优先级）

1. `docs/adr/ADR-0001`、`docs/adr/ADR-0002`（本阶段契约扩展）；
2. `docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（第 7.2 节 Book Compiler）；
3. `docs/architecture/`（BOOK-KERNEL-DESIGN、DOMAIN-MODEL、STORAGE-MODEL、SECURITY-MODEL）；
4. `MILESTONES.md`（S3 节）、`AGENTS.md`；
5. `reports/stages/S0-RESULT.md`、`S1-RESULT.md`、`S2-RESULT.md`、`S2-REVIEW.md`、`S3-PLAN.md`；
6. `schemas/source-block.schema.yaml`（ADR-0002 扩展后）与 examples；
7. `packages/aes-book/src/aes_book/compiler/`、`packages/aes-book/src/aes_book/storage/compiler_*`、
   `packages/aes-storage/src/aes_storage/migrations/versions/0003_book_compiler.py`、
   `packages/aes-cli/`；
8. `tests/`（unit/integration/contract/security/cross-platform/cli/acceptance）。

## 2. 审查核对点

### A. 冻结契约与 ADR-0002
* S0/S1/S2 冻结文件（21 Schema、registry、docs/adr、docs/architecture、MILESTONES、AGENTS）
  相对 S2 基线仅允许 ADR-0002 记录的 source-block 扩展（用 git 只读比较）；
* `source_block_id` pattern 未改；`logical_block_id` 为新增可选属性；
* block_type 枚举保留全部冻结值；
* 40 位语义（commit SHA）与冻结 pattern 一致。

### B. 范围边界
* 未提前实现 S4 知识原子、S5 实验运行器、S6 规范候选、S7 检索；
* 实验识别仅注解级，不判断成败；
* 编译只读快照、不访问网络、不执行代码。

### C. 解析与块映射
* markdown-it-py 为主解析器（无正则粗切分）；
* 21 类块覆盖（含冻结+扩展）；表格/代码/列表结构完整；
* 未知扩展保留原文 + REVIEW_REQUIRED，不静默丢失。

### D. Stable ID
* snapshot_block_id 与冻结 pattern 一致、确定性、不依赖 DB/时间/随机；
* logical_block_id 跨快照稳定、同标题重复内容可区分；
* 重复编译 ID 完全一致。

### E. Source Location
* 每个块有文件路径/起止行/列/AST 路径/标题路径/父/前后兄弟/双哈希；
* source_location 冻结字符串格式保持。

### F. 增量编译
* 新增/修改/删除/重命名文件处理正确；
* 未变化文件复用（不重解析）；版本变化触发重编译；
* identity mappings（UNCHANGED/MODIFIED/MOVED/RENAMED/NEW/REMOVED）。

### G. 持久化与迁移
* 8 张 S3 表与 0003 迁移一致；升级/降级/往返/备份；
* 编译失败不留半成品（PARTIAL 显式、usable=False）；
* 幂等（同 snapshot+version+config 复用）。

### H. 安全
* 超大文件/深嵌套/超长行/无效 UTF-8/二进制伪装/符号链接/路径穿越；
* 不渲染不执行 HTML/JS/代码；资源不下载；
* 临时文件清理、DB 失败回滚。

### I. CLI 与可复现性
* `aes book compile/inspect/inspect-block/validate/diff/status` 可用；
* 冻结命令 `aes book compile/inspect` 未更名；
* 输出哈希/块数/层级跨重复编译一致；CRLF/BOM/NFC 策略固定。

### J. 独立审查隔离流程
* 副本由待审查 Commit 构建（git archive），与主工作区物理隔离；
* 主工作区在审查期间零变化（由主 Agent 运行 verify_isolation 证明）。

## 3. 输出要求

返回：结论（BLOCKER/WARNING/INFO）+ 每项核对点证据（文件/行号/命令）+ 阻断问题可复现描述。
不得生成任何文件。
