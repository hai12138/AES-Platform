# AES Lab 规范模型（STANDARDS MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.5、8、9 节  
对应契约：`rule.schema.yaml`、`standard-rule.schema.yaml`、`rule-candidate.schema.yaml`、`profile.schema.yaml`

## 1. 规范生命周期

```text
知识原子（ACCEPTED）
  → Rule Candidate（证据等级 E0–E4）
  → 人工审核
  → Standard Rule（DRAFT → PROPOSED → EXPERIMENTAL → STABLE → DEPRECATED → REMOVED）
  → Validator / Workflow / Skill 引用
```

模型生成内容与书籍更新都不自动修改正式规范：知识变化只生成候选差异，晋升必须人工批准。

## 2. 规范领域（14 个）

| 领域 | 编号 |
| --- | --- |
| 项目基础 | AES-100 |
| Agent 架构 | AES-200 |
| 上下文工程 | AES-300 |
| 记忆与知识库 | AES-400 |
| 工具与 MCP | AES-500 |
| 安全与权限 | AES-600 |
| 评估 | AES-700 |
| 可观测性 | AES-800 |
| 性能与成本 | AES-900 |
| 部署与运行 | AES-1000 |
| 持续进化 | AES-1100 |
| 多 Agent | AES-1200 |
| Coding Agent Harness | AES-1300 |
| 多模态与实时交互 | AES-1400 |

## 3. 规则等级

```text
MUST
MUST_NOT
SHOULD
SHOULD_NOT
MAY
```

## 4. 规则状态

```text
DRAFT
PROPOSED
EXPERIMENTAL
STABLE
DEPRECATED
REMOVED
```

## 5. 验证类型

```text
STATIC
RUNTIME
SEMANTIC
MANUAL
COMPOSITE
```

* STATIC：无需运行项目即可校验（文件/结构/配置）；
* RUNTIME：需要运行评估；
* SEMANTIC：需要模型语义审查（意见不伪装成确定性失败）；
* MANUAL：人工核对；
* COMPOSITE：多个子校验组合。

## 6. 规则候选（Rule Candidate）

```yaml
candidate_id:
title:
proposed_level:
applies_to:
rationale:
verification_strategy:
remediation:
source_knowledge: [<knowledge_id>, ...]
source_experiments: [<experiment_id>, ...]
evidence_level: E0 | E1 | E2 | E3 | E4
review_status: GENERATED | REVIEW_REQUIRED | ACCEPTED | REJECTED | SUPERSEDED
```

## 7. 正式规则（Standard Rule）

```yaml
rule_id: AES-<domain>-<seq>
domain:
title:
level: MUST | MUST_NOT | SHOULD | SHOULD_NOT | MAY
status: DRAFT | PROPOSED | EXPERIMENTAL | STABLE | DEPRECATED | REMOVED
verification_type: STATIC | RUNTIME | SEMANTIC | MANUAL | COMPOSITE
description:
applies_to:
rationale:
verification_strategy:
remediation:
evidence_level:
provenance: {source_blocks, knowledge_atoms, experiments, candidate_id}
version:
effective_from:
supersedes:
parameters:
exemptions_allowed:
content_hash:
```

## 8. 证据等级门槛

| 证据等级 | 允许状态 |
| --- | --- |
| E0 | 仅知识或 MAY |
| E1 | SHOULD 候选 |
| E2 | EXPERIMENTAL |
| E3 | STABLE SHOULD |
| E4 | 通用 MUST 讨论 |

Schema 强制约束（`standard-rule.schema.yaml`）：

* STABLE ⇒ evidence_level ∈ {E3, E4}；
* STABLE ∧ MUST ⇒ evidence_level = E4；
* E0 不得成为稳定 MUST。

安全类确定性规则可走安全晋升流程，但仍需证据、理由与人工批准。

## 9. 规则审核与晋升

* `aes standard candidates`：列出候选；
* `aes standard review`：人工审核（ACCEPT/REJECT/SUPERSEDE）；
* `aes standard promote`：按门槛晋升；
* `aes standard validate`：校验规则文件；
* `aes standard diff`：版本差异。

晋升必须记录审核人、时间、理由与证据等级变化；晋升操作写入审计日志。

## 10. Profile

### 10.1 内置 Profile（至少 10 个）

```text
base-agent
conversational-agent
rag-agent
tool-agent
workflow-agent
coding-agent
realtime-agent
multimodal-agent
multi-agent
high-risk-agent
```

### 10.2 Profile 组合

```yaml
profiles:
  - base-agent
  - rag-agent
  - tool-agent
```

### 10.3 Profile 职责

* 启用适用规则；
* 配置规则参数；
* 添加专属评估；
* 选择适用 Skills；
* 选择适用改造模板。

### 10.4 约束

* Profile 不得取消基础安全 MUST 规则；
* Profile 合并必须可预测（组合语义在 S6 固化并有契约测试）；
* 高冲突组合需显式人工确认。

## 11. 豁免（Exemption）

```yaml
exemption_id:
rule_id:
profile/project:
reason:
expires_at:        # 必须带期限
approver:
created_at:
```

豁免有期限与理由；到期后重新评估。豁免记录可追溯且出现在合规报告中。

## 12. 版本与迁移

* 规则带语义化版本；
* `supersedes` 记录取代关系；
* 规则迁移（Rename/Merge/Split/Remove）有 Migration Plan；
* 项目锁定版本（project-lock）在升级前校验兼容性；
* 上游知识变化不自动修改稳定规范。

## 13. 验收要点（S6）

* 上游知识变化不自动修改稳定规范；
* E0 不得成为稳定 MUST；
* Profile 合并可预测；
* 豁免有期限和理由；
* 所有 STABLE 规则可追溯。
