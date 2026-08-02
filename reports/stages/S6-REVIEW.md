# S6 阶段独立审查：Standards Compiler 和规范治理

文档状态：S6 REVIEW
阶段：S6 Standards Compiler 和规范治理
日期：2026-08-02
审查方式：指向待审查 Commit 的隔离只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

1. 完成实现与首次完整验收（557 passed / 5 skipped / 1 deselected）后提交
   待审查 Commit `d42f951`（feat(s6): standards compiler and governance）；
2. 用 `create_review_sandbox.py --repo-root D:\product\AES-Platform --commit d42f951`
   构建只读副本 `C:\Users\董志海\AppData\Local\Temp\aes-review-hof40who`
   （git archive，与主工作区物理隔离，不含 .venv）；
3. **不启动任何可接触主工作区的审查子 Agent**（S1–S3 三次越权后正式禁止），
   由主流程在副本内完成全部核对；
4. 核对期间运行 `verify_isolation.py` → **[OK]**（主工作区零变化）；
5. 首轮审查结论：BLOCKER 无、WARNING 无；随后主流程按阶段协议追加
   S6-RESULT/S6-REVIEW 文档提交，并创建新副本复审（见 §6）。

## 1. 审查结论

**BLOCKER：无。WARNING：无。**

## 2. 核对点

### A. 冻结契约与 ADR-0005

* `git diff fcab673..d42f951` 涉及冻结区域的文件仅为：ADR-0005（新增）、
  EVIDENCE-MODEL.md、evidence-edges.yaml、standard-rule.schema.yaml、
  rule-candidate.schema.yaml 及两 Schema 的 valid/invalid 示例；
  MILESTONES/AGENTS/其余 19 Schema 零改动；
* ADR-0005 节点/边词汇与 aes-knowledge 枚举、evidence-edges.yaml、
  `StandardsEvidence.STANDARDS_EDGE_COMBOS`、`EvidenceGraph.ALLOWED_COMBOS`
  四者一致（`test_evidence_edges_registry_matches_dual_constraints` 强制校验）；
* `candidate_id`/`rule_id` 冻结 pattern 不变；CAND 数字由稳定 dedup key 派生；
* 用户需求 SCREAMING_SNAKE 名称按 ADR-0003 冻结风格映射；SUPPORTED_BY 仍由
  SUPPORTS 承担。

### B. 范围边界

* aes-standards 全量扫描 0 命中 LanceDB/Reranker/RRF/FTS5/SkillCompiler/
  Inspector/Validator/EvalRunner 等 S7–S10 符号；
* 无项目文件级违规检测、无运行时评估、无 Skill 编译、无自动项目改造；
  Verification Spec 仅供 S8 消费，S6 未实现检测逻辑。

### C. Evidence Level

* 单模型 Atom 恒 E0；退出码 0 不计 E3；仅 PASSED+阻断 Gate 全过+Artifact
  计 E3；PARTIAL/INCONCLUSIVE/NOT_REPRODUCIBLE 不计 E3；同一实验重复运行
  不升 E4；E4 仅由显式 project_validations 到达（S6 只建模接口）；
  计算明细保存在 evidence_assessments。

### D. 治理门禁

* E0 不得 STABLE；MUST 需 E4 或完整安全路径审批（威胁模型/确定性风险/安全 ADR/
  可执行验证/误报分析/人工批准）；REVIEW_REQUIRED 候选不可晋升；
  已 REJECTED 候选不被静默覆盖；晋升写入 GovernanceReview；
* 发布前校验未解决冲突、依赖环、STABLE/MUST 证据门槛；Release/Snapshot 不可变。

### E. 安全

* 无 `shell=True`；SQL 参数化；Profile 不能取消 AES-600 安全 MUST；
  参数低于安全下限被诊断；豁免必须带期限/风险接受，安全 MUST 需更高审批，
  过期豁免自动失效；模型输出仅填充受限字段（level/status 恒由证据决定）。

### F. 持久化与迁移

* 0006 升级/降级（→0005）/往返/幂等/迁移前备份测试通过；S1–S5 表零改动；
  Rule Candidate/Rule 版本历史只增；已发布版本与 Snapshot 无更新路径；
  唯一例外为 Rule 当前版本指针与 Exception/Review 状态元数据。

### G. 初始内容

* 14 领域、10 Profile、8 规则全部通过冻结 Schema 校验
  （`test_initial_standards_content_parse`）；种子导入校验 STABLE/MUST 证据门槛，
  SEMANTIC 规则不得成为确定性 MUST。

### H. CLI

* 冻结命令 candidates/review/promote/reject/inspect/list/diff/validate/release/
  snapshot/migrate-plan 未更名；profile/exception 命令可用；治理操作支持
  `--dry-run` 并要求原因，无通用 `--yes` 绕过。

### I. 增量与幂等

* 相同输入哈希复用 Compiler Run（output_hash 一致）；Atom/Result 变化重评估
  候选；已发布规则只进入 REVIEW_REQUIRED/影响报告，永不自动修改。

## 3. INFO（通过项）

* S0–S5 契约与报告可读；S1–S5 表未改动；冻结 Schema 除 ADR-0005 授权外零改动；
* 全量验收命令最终状态：全部退出码 0（见 S6-RESULT.md §4）；
* 审查期间主工作区零越权（verify_isolation [OK]）。

## 4. 结论

S6 验收标准全部满足：Evidence Level 结构化计算、Candidate/Rule 生命周期、
Profile 可预测组合、豁免有期限与理由、Release/Snapshot 不可变、版本 Diff 与
Migration Plan、规范可追溯、测试全部通过、独立审查无阻断、验收命令退出码 0。
可提交最终 Commit 并创建 S6 Tag。
