# S4 阶段独立审查：Knowledge Atomizer 和 Evidence Graph

文档状态：S4 REVIEW
阶段：S4 Knowledge Atomizer 和 Evidence Graph
日期：2026-08-02
审查方式：指向待审查 Commit 的隔离只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

1. 完成实现与首次验收后提交待审查 Commit `6dcf791`；
2. 从该 Commit 用 `create_review_sandbox.py --commit 6dcf791` 构建只读副本
   `aes-review-eqs7ad_q`（git archive，副本与主工作区物理隔离）；
3. **不启动任何可接触主工作区的审查子 Agent**（S1–S3 三次越权后正式禁止），
   由主流程在副本内完成全部核对；
4. 核对期间运行 `verify_isolation.py` → **[OK]**（主工作区零变化）；
5. 发现 1 项 WARNING：ADR-0003 授权扩展的 `EVIDENCE-MODEL.md` 未同步更新
   （冻结文档仍为 15 节点/13 边，代码与注册表已实现 20/20）；
6. 主流程按协议修复（EVIDENCE-MODEL.md 追加 ADR-0003 节点/边清单），
   重新提交 `ecaeb92`，创建新副本 `aes-review-k0o4emr4` 复审：
   修复内容核对通过，`verify_isolation.py` → **[OK]**；
7. 旧副本校验的 [FAIL]（EVIDENCE-MODEL.md 变更）为主流程修复所致，
   属协议预期流程（修复 → 重新提交 → 新副本复审），非审查越权。

## 1. 审查结论

**BLOCKER：无。**

## 2. 核对点

### A. 冻结契约与 ADR-0003

* `git diff c2d10cd..6dcf791 -- schemas registry docs/adr docs/architecture MILESTONES.md AGENTS.md`
  仅 4 个文件：ADR-0003（新增）、`schemas/knowledge-atom.schema.yaml`、
  `schemas/examples/valid/knowledge-atom.yaml`、`registry/architecture/evidence-edges.yaml`；
* 修复后 Commit `ecaeb92` 追加 `docs/architecture/EVIDENCE-MODEL.md`（ADR-0003 授权扩展）；
* `knowledge-atom`：`review_status` 追加 ARCHIVED，新增 review_reason/supersedes/
  extractor_*/model_name/prompt_id/source_compile_run/created_at/updated_at（optional）；
  `type` 13 类冻结驼峰枚举与 `generation_method` 不变；
* 证据图：15 冻结节点 + 5 新增（CompileRun/AtomizationRun/ReviewDecision/
  ExperimentDeclaration/ExternalReference）；13 冻结边 + 7 新增
  （COMPILED_FROM/REFINES/DUPLICATES/RELATED_TO/DECLARES_EXPERIMENT/
  REFERENCES_EXTERNAL/REVIEWED_AS）；SUPPORTED_BY 由冻结 SUPPORTS 承担（已记录）；
* 21 个公共 Schema 数量不变；其余 20 个 Schema 零改动。

### B. 范围边界

* `aes-knowledge` 仅含 atomizer/context/dedup/review/extractors/evidence/storage/model；
  无 RuleCandidate/StandardRule（S6）、Reranker/LanceDB/向量检索（S7）、
  Inspector/Validator（S8）、Skill Compiler（S10）、实验运行器（S5）业务代码
  （枚举命中仅为冻结节点词汇）；
* 模型内容不自动进入规范；不自动覆盖人工接受结果。

### C. 确定性提取

* 13 类提取器单元测试覆盖；组合 AST 节点类型/标题路径/列表/表格/上下文，
  正则仅局部辅助；Procedure/Checklist 仅从 LIST/LIST_ITEM/HEADING 触发且窗口内全局去重；
* 每候选带结构化 BlockRef（id/compile_run/snapshot/file/role/span）。

### D. 模型辅助

* 集成 `ExtractionModelProvider`；JSON Schema 严格校验（additionalProperties False +
  model 元数据白名单）；无效输出拒绝；瞬态失败重试（默认 2 次）；超时/不可用降级；
* 记录 provider/model_name/model_version/prompt_id/prompt_version + 响应哈希；
  模型自评置信度仅入 meta；模型候选默认 REVIEW_REQUIRED；
* Fake/Deterministic Provider 测试，无真实网络与模型依赖。

### E. Context Assembly

* 窗口含标题路径/父 Section/前后相邻块/关联表代码（同章节边界）；primary 不入 window；
  max_blocks=16/max_chars=32KB；翻译文档跳过（不与中文正文合并）；版本化。

### F. 去重与冲突

* EXACT/NORMALIZED 自动跳过；NEAR/冲突 → REVIEW_REQUIRED + DUPLICATES/CONTRADICTS 边；
  冲突阈值 0.65（标题相似 + 语句低相似）；不自动合并近似知识。

### G. 生命周期与审核

* 确定性高置信（≥0.6）+ 来源完整 → AUTO_RULE 接受（规则 id 记录）；
  模型/低置信/冲突/近似 → REVIEW_REQUIRED；缺来源 → REJECTED；
  决策记录操作者类型/原因/时间；SUPERSEDES/ARCHIVED 支持（ADR-0003）；
  被拒绝不进入 ACCEPTED 索引。

### H. Evidence Graph

* 节点/边由 `registry/architecture/evidence-edges.yaml` + 代码双重约束；
  无悬空节点、非法组合拒绝、SUPERSEDES/REFINES/DUPLICATES 环检测；
  validate() 报告悬空/非法边/环。

### I. 追溯

* TraceService：Atom→Block→File→Snapshot（含 source_location）；
  atoms_for_block/compile_run；EvidenceGraph.path（BFS）；8 类查询集成测试通过。

### J. 增量原子化

* 未变化块复用（logical id + content_hash 对齐）；修改产生新候选；
  删除块 → 全部来源消失的 ACCEPTED 原子标记 REVIEW_REQUIRED（原因记录）；
  重命名保持内容连续性；`--full-rebuild` 重建且输出哈希一致。

### K. 持久化与迁移

* 10 张 S4 表 + 0004 迁移（升级/降级/往返/幂等/迁移前备份）；FK/唯一约束；
  `persist_atomization` 单事务持久化：中断整体回滚，无 ACCEPTED 半成品；
  历史版本保留（knowledge_atom_versions）；不将 S6 字段塞入 Atom 表。

### L. 安全

* Prompt Injection 文本仅作不可信数据（测试覆盖）；恶意模型字段拒绝；
  SQL 注入参数化；图环/非法边；中断/DB 失败不留半成品；日志脱敏复用 S1；
  书籍内容不当作系统指令执行。

### M. CLI

* `aes knowledge build/status/inspect/list/review/accept/reject/trace` 与
  `aes evidence node/neighbors/path/validate` 全部可用；冻结命令 `build/review/trace`
  未更名；accept/reject 要求 `--reason` 且支持 `--dry-run`。

## 3. WARNING（建议）

1. 审查期发现并已修复：EVIDENCE-MODEL.md 未同步 ADR-0003 扩展（已随 `ecaeb92` 修复并复审）；
2. 模型候选 confidence 恒为 0.0（系统置信度），建议后续阶段引入"确定性置信度评估"
   与模型自评分离的正式策略并记录于文档；
3. `_result_from_run` 通过 meta.run_id 过滤原子，建议后续增加 run→atom 直连查询优化；
4. 继承 S1–S3：Windows 符号链接用例需补跑、Python 3.13 datetime 验证（S13 前）。

以上均不构成阻断。

## 4. INFO（通过项）

* S0–S3 契约与报告可读；S1–S3 表未改动；冻结 Schema 除 ADR-0003 授权外零改动；
* 验收命令最终状态：全部退出码 0（见 S4-RESULT.md）；
* 审查期间主工作区零越权（两次 verify_isolation [OK]；旧副本 [FAIL] 为主流程修复预期）。

## 5. 结论

S4 验收标准全部满足：所有接受知识均有来源、模型内容标记 Provider/Prompt、
被拒绝不进入正式索引、任意知识可追溯原文、增量原子化可用、测试全部通过、
独立审查（Commit 只读副本 + 主流程复核）无阻断、验收命令退出码 0。
可提交最终 Commit 并创建 S4 Tag。
