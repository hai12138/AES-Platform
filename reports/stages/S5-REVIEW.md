# S5 阶段独立审查：Experiment Registry 和 Harness

文档状态：S5 REVIEW
阶段：S5 Experiment Registry 和 Harness
日期：2026-08-02
审查方式：指向待审查 Commit 的隔离只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

1. 完成实现与首次完整验收（498 passed / 5 skipped / 1 deselected）后提交
   待审查 Commit `8c73098`（feat(s5): experiment registry and harness）；
2. 用 `create_review_sandbox.py --repo-root D:\product\AES-Platform --commit 8c73098`
   构建只读副本 `C:\Users\董志海\AppData\Local\Temp\aes-review-6sfjuf1o`
   （git archive，与主工作区物理隔离，不含 .venv）；
3. **不启动任何可接触主工作区的审查子 Agent**（S1–S3 三次越权后正式禁止），
   由主流程在副本内完成全部核对；
4. 核对期间运行 `verify_isolation.py --repo-root D:\product\AES-Platform
   --review-root <副本>` → **[OK]**（主工作区零变化）；
5. 首轮审查结论：BLOCKER 无、WARNING 无；随后主流程按阶段协议追加
   S5-RESULT/S5-REVIEW 文档提交，并创建新副本复审（见 §6）。

## 1. 审查结论

**BLOCKER：无。WARNING：无。**

## 2. 核对点

### A. 冻结契约与 ADR-0004

* `git diff ca21b7d..8c73098` 涉及冻结区域的文件仅为：
  `docs/adr/ADR-0004-…`（新增）、`docs/architecture/EVIDENCE-MODEL.md`、
  `registry/architecture/evidence-edges.yaml`、`schemas/experiment-result.schema.yaml`、
  `schemas/examples/valid/experiment-result.yaml`；MILESTONES/AGENTS/其余 19 Schema 零改动；
* ADR-0004 节点/边词汇与 aes-knowledge 枚举、evidence-edges.yaml、
  `ExperimentEvidence.EXPERIMENT_EDGE_COMBOS`、`EvidenceGraph.ALLOWED_COMBOS`
  四者一致（`test_evidence_edges_registry_matches_dual_constraints` 强制校验）；
* experiment-result status 纯追加 4 值；valid 示例更新为 INCONCLUSIVE；
* 用户需求 SCREAMING_SNAKE 名称按 ADR-0003 确立的冻结风格映射（节点驼峰、边大写）；
  SUPPORTED_BY 继续由冻结 SUPPORTS 承担。

### B. 范围边界

* aes-experiments 仅含 registry/harness/evidence/storage/model/policy/paths/service；
  全量扫描 0 命中 RuleCandidate/StandardRule/LanceDB/Reranker/FTS5/SkillCompiler/
  Inspector/Validator/Standards 等 S6–S10 符号；
* 无向量检索、无规范晋升、无项目校验、无 Skill 编译；实验结果不自动创建规则。

### C. 概念分层与状态

* Declaration→Candidate→Registered Experiment→Run→Result 五层严格区分；
  Registry/Preparation/Run/Result 四套状态机按任务书枚举实现；
  Run COMPLETED ≠ PASSED；退出码 0 ≠ 通过；缺失核心指标 → INCONCLUSIVE/INVALID；
  阻断 Gate 失败不得 PASSED；Manual Review 未完成不得 PASSED（测试覆盖）。

### D. 上游状态导入

* 原始文本/来源/映射规则/置信度分离；`upstream_declared_status` 与
  `aes_registry_status` 分开存储；不确定 → REVIEW_REQUIRED（confidence=0）；
  README/目录存在不当作运行证据（S2 四维字段独立登记，测试覆盖）。

### E. 安全

* `subprocess.Popen` 固定 `shell=False`，argv 数组校验（$()/反引号/控制字符拒绝）；
  Shell Runner 默认禁用；非白名单可执行文件拒绝；
* 环境变量白名单 + 代理/云凭证剔除 + HOME 指向工作区（泄漏测试验证输出无敏感值）；
* 审批绑定 experiment+版本+操作+范围+过期；无永久允许；未审批运行被拒；
* 工作区/Artifact/Fixture 路径穿越与符号链接逃逸拒绝；Windows 保留名拒绝；
* 超时杀进程树（Windows taskkill /T /F、POSIX killpg）；Artifact 大小限制+哈希；
* Run/Result 不可变（update_run_status 对终态拒绝；result 每 run 唯一约束）；
  唯一可更新字段为 result.review_status 元数据。

### F. Harness 与 Runner

* 正式接口 9 类（ExperimentRunner/EnvironmentProvider/WorkspaceProvider/
  ResourceLimiter/MetricCollector/GateEvaluator/ArtifactCollector/CleanupHandler/
  ApprovalProvider）；按类型策略选 Runner，不按标题/章节硬编码；
* 7 类 Gate 确定性判定（THRESHOLD/RANGE/BOOLEAN/EXACT_MATCH/SET_MEMBERSHIP/
  CUSTOM_DETERMINISTIC/MANUAL_REVIEW）；环境指纹含 os/python/arch/时区/种子/版本；
* Artifact 持久化到受控 artifacts 根目录（工作区清理后仍可读取）。

### G. 持久化与迁移

* 0005 升级/降级（→0004）/往返/幂等/迁移前备份测试通过；S1–S4 表零改动；
  `persist_result` 单事务 + flush 保证 FK 顺序，中断整体回滚；
  17 张表唯一约束/外键完整；stdout/stderr 不入主库。

### H. CLI

* 冻结命令 discover/prepare/run/report 未更名；任务书 15 命令全部可用；
  风险操作支持 `--dry-run` 并要求原因/审批；Terminal+JSON 输出。

### I. 增量与幂等

* 相同快照重复 discover created=0/reused=N（幂等）；新 Commit 产生新候选；
  声明修改产生新候选；声明删除保留已登记实验；历史结果不删除。

## 3. INFO（通过项）

* S0–S4 契约与报告可读；S1–S4 表未改动；冻结 Schema 除 ADR-0004 授权外零改动；
* 全量验收命令最终状态：全部退出码 0（见 S5-RESULT.md §4）；
* 审查期间主工作区零越权（verify_isolation [OK]）；
* S3 编译器嵌套实验 scope 修复有回归测试，且未改变公共契约/Block ID。

## 4. 结论

S5 验收标准全部满足：实验数量动态发现、目录存在≠通过、Runner 不执行未批准脚本、
失败/部分/不可判定被正确表示、实验可追溯至书籍章节与快照、测试全部通过、
独立审查（Commit 只读副本 + 主流程复核）无阻断、验收命令退出码 0。
可提交最终 Commit 并创建 S5 Tag。
