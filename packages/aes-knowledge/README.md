# aes-knowledge

Book Kernel：知识原子提取（确定性 + 模型辅助）、Review Queue、知识索引（S4 实现）。
# aes-knowledge

AES Lab Knowledge Atomizer 与 Evidence Graph（S4）。

## 能力

* 13 类知识原子（冻结驼峰枚举：Concept/Principle/Pattern/AntiPattern/DecisionGuide/
  Procedure/Checklist/Metric/Constraint/FailureMode/ExperimentClaim/EvidenceClaim/
  OpenQuestion）；
* 确定性提取器（组合 AST/标题路径/列表/表格/上下文，正则仅局部辅助）；
* 可选模型辅助提取（ExtractionModelProvider 集成，输出 JSON Schema 校验、失败降级、
  Provider/Prompt 记录、模型自评置信度不入系统 confidence）；
* Context Assembly（窗口/章节边界/代码-正文关联/翻译隔离，版本化）；
* 去重与冲突（完全/规范化/近似/补充/冲突/版本替代，近似重复 → REVIEW_REQUIRED）；
* Review Queue 与生命周期（GENERATED→REVIEW_REQUIRED→ACCEPTED/REJECTED/SUPERSEDED/ARCHIVED，
  自动审核记录规则 id，审核行为记录操作者/原因/时间）；
* Evidence Graph（20 节点 / 20 边，允许组合注册表 + 代码双重约束，无悬空节点、
  非法边拒绝、SUPERSEDES/REFINES/DUPLICATES 环检测）；
* Traceability（Atom→Block→File→Snapshot 完整链）；
* 增量原子化（基于 S3 Compile Diff，未变化块复用、删除块孤儿原子标记 REVIEW_REQUIRED）；
* `aes knowledge` / `aes evidence` CLI。
