# S6 阶段结果：Standards Compiler 和规范治理

文档状态：S6 RESULT
阶段：S6 Standards Compiler 和规范治理
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.5、8、9、15 节；
`MILESTONES.md` S6 节；`AGENTS.md`；`docs/adr/ADR-0001/0002/0003/0004/0005`；S5-RESULT/S5-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S5 Commit `fcab673` / Tag `aes-s5-accepted`（已验收；S6 扩展经 ADR-0005）
日期：2026-08-02

## 1. 目标

将经过审核的 Knowledge Atom、Experiment Result 与来源证据编译为可审核的
Rule Candidate，并建立 Standard Rule、Profile、豁免、冲突、版本、迁移与
生命周期治理系统（详见 S6-PLAN §1）。严格执行：
书籍正文 ≠ 正式规范；Knowledge Atom ≠ 正式规范；实验通过 ≠ 正式规范；
Rule Candidate ≠ Standard Rule；STABLE SHOULD ≠ MUST；单一项目验证 ≠ 通用规则。

## 2. 完成内容

### 2.1 aes-standards（新包，22 个模块）

```text
packages/aes-standards/src/aes_standards/
├── service.py         StandardsService（编译/治理/Profile/豁免/Release/迁移/种子加载）
├── compiler.py        Standards Compiler（确定性候选 + 可选模型辅助 + 增量 + 幂等）
├── evidence_level.py  Evidence Level E0–E4 结构化计算（退出码 0 不计 E3）
├── governance.py      审核/晋升门禁/废弃/移除/替代 + 安全路径
├── profiles.py        Profile 注册/继承/组合/参数解析/安全保护
├── exceptions.py      豁免生命周期（期限/风险接受/安全更高审批/过期失效）
├── releases.py        SemVer/Release/Snapshot（不可变）/Diff/影响分析
├── migration.py       规范迁移模型与影响分析（不执行项目代码迁移）
├── verification.py    Verification Spec 生成（STATIC…NOT_AUTOMATABLE）
├── domains.py         14 个规范领域注册表
├── evidence.py        规范域证据图（PROPOSES/PROMOTED_TO/RELEASED_IN…）
├── storage/           22 张表 ORM + StandardsRepository
└── model/             枚举 + Candidate/Rule/Profile/Release/Exception 类型
```

### 2.2 数据表与迁移（Alembic 0006）

`rule_candidates`、`rule_candidate_versions`、`rule_candidate_sources`、
`evidence_assessments`、`standard_rules`、`standard_rule_versions`、
`rule_verification_specs`、`rule_parameters`、`rule_dependencies`、
`rule_conflicts`、`rule_reviews`、`profiles`、`profile_versions`、
`profile_rules`、`profile_parameters`、`standard_releases`、
`standard_snapshots`、`standard_snapshot_rules`、`standard_exceptions`、
`standard_migrations`、`governance_diagnostics`、`standards_compiler_runs`
（22 张）；升级/降级（0006→0005）/往返/幂等/迁移前备份测试通过；S1–S5 表零改动。
已发布 Rule Version、Release、Snapshot 不可变（无 UPDATE/DELETE 路径，
唯一例外为 Rule 当前版本指针与 result 元数据）；历史 Review 只增不改。

### 2.3 CLI（aes standard / aes profile / aes exception）

```text
aes standard compile/candidates/candidate/review/promote/reject/inspect/list
           /diff/validate/release/snapshot/migrate-plan/deprecate/remove
aes profile list/inspect/resolve/validate
aes exception request/approve/reject/revoke/list
```

冻结命令 candidates/review/promote/reject/inspect/list/diff/validate/release/
snapshot/migrate-plan 未更名；治理操作支持 `--dry-run`、显示证据/影响、要求原因、
无通用 `--yes` 绕过门禁。

### 2.4 契约变更（ADR-0005，ACCEPTED）

* 证据图：新增节点 `StandardRuleVersion/StandardRelease/StandardSnapshot/
  Exception/GovernanceReview`；新增边 `PROPOSES/PROMOTED_TO/INCLUDED_IN/
  REQUIRES/CONFLICTS_WITH/EXEMPTED_BY/RELEASED_IN`；既有边扩展允许组合
  （DERIVED_FROM/PROMOTED_TO/APPLIES_TO/SUPERSEDES/REVIEWED_AS/CONTAINS/CONTRADICTS）；
  `registry/architecture/evidence-edges.yaml` 与代码双重约束；
* `standard-rule.schema.yaml` v1.0 → v1.1：`provenance.source_blocks` minItems 1→0，
  新增 author_type/creation_reason/evidence_gaps/review_status 与规则治理可选字段；
* `rule-candidate.schema.yaml` v1.0 → v1.1：`source_knowledge` minItems 1→0，
  新增 version/proposed_status/verification_spec/evidence_assessment 等可选字段；
* `candidate_id`（`^CAND-[0-9]+$`）与 `rule_id`（`^AES-[0-9]{3,4}-[0-9]{3}$`）
  冻结 pattern 不变；21 个公共 Schema 数量不变。

### 2.5 初始规范内容（standards/）

* `standards/domains.yaml`：14 个规范领域元数据；
* `standards/profiles/`：10 个 Profile 骨架（base-agent 为基础，可继承/组合）；
* `standards/rules/`：8 条初始规则（工具超时/危险写授权/循环终止/Gate 判定/
  来源追溯/模型治理/备份/验收基线），全部带结构化 Verification Spec、
  provenance（author_type/evidence_gaps）并受证据门槛校验；
* `standards/exceptions/`、`standards/migrations/`：示例文档。

## 3. 环境与依赖

* uv 缓存环境问题同前（`$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`，
  非产品缺陷）；无新增外部依赖（aes-standards 依赖 aes-core/aes-storage/
  aes-book/aes-knowledge/aes-experiments）；
* 测试全部本地 Fixture，无网络、无真实模型；模型辅助测试用 Fake Provider；
* 真实 ai-agent-book 网络测试仍默认不执行（`-m "not network"`，1 deselected）。

## 4. 测试命令与结果（最终状态）

Compiler 版本 0.1.0；Prompt 版本 1；Fixture 为本地 Git 仓库
（S6 语料：4 章节 + 状态文件 + 1 个运行脚本）；Standard Release AES 1.0.0（验收内）。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 37 packages（aes-standards 入栈） |
| `uv run pytest tests/unit` | 0 | 256 passed |
| `uv run pytest tests/integration` | 0 | 132 passed |
| `uv run pytest tests/contract` | 0 | 85 passed |
| `uv run pytest tests/security` | 0 | 46 passed，5 skipped |
| `uv run pytest tests/cross-platform` | 0 | 21 passed |
| `uv run pytest tests/cli` | 0 | 10 passed |
| `uv run pytest tests/acceptance` | 0 | 7 passed |
| `uv run pytest tests/network` | 0 | 1 deselected（默认不执行） |
| `uv run pytest`（全量） | 0 | 557 passed，5 skipped，1 deselected |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK]（含 ADR-0005 词汇） |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（5 项，全部为既有 Windows 符号链接权限问题）

1. S1 符号链接用例 ×2；2. S2 符号链接逃逸 + 前置检查 ×2；3. S3 快照符号链接用例。
补跑：`uv run pytest tests/security -k "symlink" -v`。

## 5. 性能基线（S6 首测，本机 Windows，本地 Fixture）

| 指标 | 值 |
| --- | --- |
| Accepted Atom 数 | 7 |
| Experiment Result 数 | 1（PASSED，E3） |
| Candidate 数 | 6（其中 E3 6） |
| 冲突 / REVIEW_REQUIRED | 0 / 0（首测；测试覆盖冲突与 REVIEW_REQUIRED 场景） |
| 正式规则数 | 8（初始）+ 晋升规则（验收内 1） |
| Profile 数 | 10 |
| 编译耗时 | 0.113 s |
| 增量编译耗时 | 0.006 s |
| 晋升耗时 | 0.029 s |
| Profile 解析耗时 | 0.004 s |
| Release+Snapshot 耗时 | 0.043 s |
| 数据库增长 | 1,277,952 bytes（含 S1–S5 表） |
| 峰值内存 | 未单独测量 |

预算对照：500 Atom 编译 < 10s、增量 < 2s、Profile 解析 < 1s —— 实测 0.113s/0.006s/0.004s 达标。

## 6. 独立审查隔离（固定流程）

* 提交 `d42f951`（feat(s6)）→ 副本 `aes-review-hof40who` → 主流程在副本内完成
  只读核对（未启动审查子 Agent）→ `verify_isolation.py` → **[OK]**（主工作区零变化）；
* 首轮审查无 BLOCKER/WARNING（详见 S6-REVIEW.md）；随后追加 RESULT/REVIEW 文档提交并复审。

## 7. 安全检查

* 书籍/模型/stdout 文本一律视为不可信数据；Prompt Injection 只进入候选文本，
  不成为系统指令（测试覆盖）；
* 模型辅助输出仅填充 summary/description 等字段，proposed_level/status 恒由
  证据计算；模型候选默认 REVIEW_REQUIRED；
* E0 不得 STABLE；MUST 需 E4 或安全路径（威胁模型/确定性风险/安全 ADR/
  可执行验证/误报分析/人工批准）；
* Profile 不得取消 AES-600 安全 MUST（protected_rule_scope 强制）；
* 参数低于安全下限被诊断；豁免必须有期限与风险接受，安全 MUST 需更高审批；
* 依赖环检测、未解决冲突阻止 Release、已发布 Release/Snapshot 不可变；
* SQL 注入参数化、产品代码无本机路径硬编码（机器扫描 0 命中）。

## 8. 已知风险与技术债

* E4 仅建模接口（project_validation_count），真实项目验证数据由 S8+ 产生；
* SEMANTIC 校验的规则不得成为确定性 MUST（Verification Spec 标记），
  语义审查器实现留待 S9；
* 种子初始规则的知识原子引用（KA-aab-*）为文档性标识，真实 ai-agent-book
  原子入库后需在 S13 升级演练中核对；
* 继承 S1–S5：Windows 符号链接补跑、Python 3.13 datetime 验证（S13 前）。

## 9. 与最终架构偏差

无偏差。Candidate/Rule/Profile/豁免/版本/Release/Snapshot/迁移/追溯均按最终架构实现；
未提前实现 S7 检索、S8 项目 Validator 检测、S9 运行时评估、S10 Skill 编译；
冻结契约扩展经 ADR-0005 且向后兼容。

## 10. 下一阶段前置条件

* S6 全部验收命令退出码 0（本报告 §4）；
* 独立审查（Commit 只读副本 + 主流程复核）无阻断问题（S6-REVIEW.md）；
* 用户明确同意进入 S7。
