# AES Lab Skills 架构（SKILLS ARCHITECTURE）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 11、12 节  
对应契约：`skill-manifest.schema.yaml`、`workflow-definition.schema.yaml`、`adapter-capability.schema.yaml`

## 1. 定位

Skill 是 AES Lab 把规范、工作流与工具能力交付给 Coding Agent 的载体：

```text
Skill 职责：
选择工作流程 → 调用 AES CLI → 调用 AES MCP → 获取规则和知识
→ 执行项目修改 → 运行验证 → 返回证据
```

禁止：

* Skill 保存完整书籍正文；
* Skill 自行判断规则是否通过；
* Skill 用自身判断替代 Validator / Evaluation Result。

完成结果必须来自 Validator 或 Evaluation Result。

## 2. 通用 Skill 清单（16 个）

```text
aes-init-agent-project
aes-plan-agent-project
aes-audit-agent-project
aes-review-agent-architecture
aes-review-context-engineering
aes-review-memory-rag
aes-review-tools-mcp
aes-review-security
aes-bootstrap-evaluation
aes-review-observability
aes-optimize-performance
aes-review-multi-agent
aes-migrate-agent-project
aes-release-gate
aes-reproduce-book-experiment
aes-distill-project-experience
```

## 3. 源格式（开放 Agent Skills）

```text
skill-name/
├── SKILL.md
├── scripts/
├── references/
├── assets/
└── tests/
```

源文件存放于 `skills/source/`；编译产物存放于 `skills/compiled/`；扩展存放于 `skills/extensions/`。

## 4. Skill Manifest

```yaml
skill_id: aes-<name>
name:
version:
description:
format: OPEN_AGENT_SKILLS
path: skills/source/<name>/
entry: SKILL.md
scripts:
references:
assets:
tests:
capabilities:            # 该 Skill 依赖的工具能力
workflows: [<workflow_id>, ...]
eval_refs: [<evaluation_dataset_id>, ...]
profiles: [<profile_id>, ...]
license:
author:
content_hash:
```

## 5. 生命周期

```text
source（开放格式）
  → aes skills build（Skill Compiler）
  → compiled（按 Adapter 能力选择输出形态）
  → aes skills validate（结构/链接/内容哈希）
  → aes skills install（安装到目标工具，幂等 + 备份）
  → aes skills test（Skill Evals）
```

## 6. Skill Compiler

输入：SKILL.md + scripts + references + assets + 工作流定义。

输出：按目标 Adapter 能力裁剪的产物：

* 支持原生 Skill：直接生成目标格式（Claude Code / Codex 等）；
* 不支持原生 Skill：降级为规则文件 / AGENTS.md / CLI-only（见 ADAPTER-ARCHITECTURE.md）。

编译器保证：

* Skill 不内嵌完整书籍正文；
* 引用的规则通过 `aes_get_rule` / CLI 获取；
* 判定通过引用 Validator / Evaluation Result；
* 产物可哈希、可重复构建。

## 7. Skill Validation

* 结构校验（SKILL.md 存在且可解析）；
* 链接校验（references/scripts/assets 路径有效）；
* 能力校验（声明的 capabilities 与目标 Adapter 匹配）；
* 内容校验（不含完整书籍正文、不含硬编码规范全集）；
* 安全校验（脚本不含未批准外部执行、凭据明文）。

## 8. Skill Evals

两类评估：

* Trigger Evals：不相关任务不误触发（负样本）；
* Result Evals：使用 Skill 后结果优于基线（正样本 + 基线对比）。

评估使用 `knowledge/evaluation-datasets/` 中的数据集，输出 Evaluation Result 并记录证据。

## 9. 与工作流的关系

Workflow Definition 描述步骤与门禁；Skill 实现或调用工作流：

```yaml
workflow_id:
name:
version:
trigger_conditions:
steps:
  - step_id
    action
    tool: CLI | MCP | SKILL
    inputs / outputs
    guard_conditions
skills_used:
eval_refs:
status: DRAFT | ACTIVE | DEPRECATED
```

## 10. 验收要点（S10）

* Skill 可被正确发现；
* 不相关任务不误触发；
* 使用 Skill 后结果优于基线；
* Skill 不复制整套规范；
* 完成结论引用 Validator / Evaluation Result。
