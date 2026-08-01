# S2 独立只读审查任务书

审查对象：AES Lab S2 阶段（ai-agent-book 镜像和来源治理）
审查方式：隔离只读副本（技术隔离，禁止任何写入）
审查人：独立只读审查 Agent

## 0. 硬性约束（违反即终止审查）

1. 你只能在隔离副本目录内读取文件；
2. 禁止对主工作区（`D:\product\AES-Platform`）和隔离副本执行任何写操作；
3. 禁止使用 `apply_patch`、文件写入命令、`git` 写命令；
4. 如需查看命令输出，只允许只读命令（如 `Get-Content`、`Select-String`）；
5. 不得运行会写文件的测试（主 Agent 已执行并记录结果）；
6. 你的审查结论通过最终消息返回，不得生成任何报告文件；
7. 隔离副本路径以任务消息中给出的为准，不得自行推导。

## 1. 审查依据（按优先级）

1. `docs/adr/`（已接受 ADR）；
2. `docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE 第 7.1、15 节）；
3. `docs/architecture/`（SYSTEM-ARCHITECTURE、DOMAIN-MODEL、STORAGE-MODEL、SECURITY-MODEL、BOOK-KERNEL-DESIGN）；
4. `MILESTONES.md`（S2 节）、`AGENTS.md`；
5. `reports/stages/S0-RESULT.md`、`S0-REVIEW.md`、`S1-RESULT.md`、`S1-REVIEW.md`、`S2-PLAN.md`；
6. `schemas/*.schema.yaml`（21 个冻结公共 Schema）；
7. `registry/architecture/module-dependencies.yaml`、`registry/architecture/pipelines.yaml`；
8. `packages/aes-book/`、`packages/aes-core/`、`packages/aes-storage/` 代码；
9. `tests/`（unit/integration/contract/security/cross-platform/acceptance/network）；
10. `scripts/review-isolation/`、`docs/development/review-isolation.md`。

## 2. 审查核对点

### A. 冻结契约无退化
* S0 的 21 个公共 Schema、`registry/architecture/`、`docs/adr/`、`docs/architecture/`、
  `MILESTONES.md`、`AGENTS.md` 相对 S1 基线是否零改动（用 git 只读比较）；
* 新增错误码/配置为向后兼容扩展，未改既有值；
* `STORAGE_SCHEMA_VERSION` 保持 1（0002 为纯增量迁移）是否合理记录。

### B. S2 范围边界
* 未提前实现 S3（Markdown AST Book Compiler/Source Block）、S4（知识原子）、
  S5（实验执行器）等业务能力；
* 未把 Book Block/Knowledge Atom 数据提前塞入来源表；
* 外部仓库只登记、不自动克隆。

### C. 不可变快照与幂等
* 相同 Commit 重复同步是否幂等；新 Commit 是否创建新快照且不覆盖旧快照；
* 内容哈希/清单哈希/文件清单是否可复算；
* 激活指针切换/回滚/current.json 一致性；
* 中断恢复是否只接受完整性验证通过的目录。

### D. ai-agent-book 来源策略
* `book/` 权威正文、翻译隔离、实验数量动态发现（无硬编码 95）；
* `docs/EXPERIMENT_STATUS.md` 单独登记；四状态分离；
* 外部引用记录 Commit 与许可证，未知许可证 REVIEW_REQUIRED。

### E. License 治理
* 已知许可证识别与置信度；未知/缺失/歧义 → REVIEW_REQUIRED 且不打包；
* 主仓库许可证不推导为外部仓库许可证。

### F. 安全边界
* URL/路径校验、目录穿越、符号链接逃逸、恶意文件名；
* 子模块不初始化、Hooks 不执行、不执行仓库脚本/不装依赖/不跑实验；
* 超时、磁盘不足、中断恢复、临时目录清理、失败不留半成品快照；
* 产品代码无本机路径/用户名硬编码。

### G. 数据模型与迁移
* 9 张来源表与 0002 迁移一致；升级/降级/往返/迁移前备份；
* 迁移失败回滚；业务含义不复用字段。

### H. 测试与验收
* 单元/集成/契约/安全/跨平台/验收测试覆盖是否真实（非 Mock 证明）；
* 网络测试默认不执行且失败不被当作产品失败；
* Windows 符号链接 skip 处理与补跑命令是否合规。

### I. 独立审查隔离机制
* `scripts/review-isolation/` 与 `tests/security/test_review_isolation.py`
  是否真正证明审查环境无法修改主工作区；
* `docs/development/review-isolation.md` 与 S2-PLAN 记录是否一致。

## 3. 输出要求

返回：
* 结论：BLOCKER / WARNING / INFO；
* 每个核对点的结论与证据（文件/行号/命令）；
* 阻断问题的可复现描述。

不得生成 `S2-REVIEW.md` 或任何文件。
