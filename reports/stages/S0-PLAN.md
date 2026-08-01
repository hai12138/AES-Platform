# S0 阶段实施计划：产品契约与最终设计

文档状态：IMPLEMENTATION PLAN（S0）  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）  
执行人：AES Lab 主开发 Agent（root）

## 1. 阶段目标

S0 的目标不是“做一个最小可运行版本”，而是把最终产品方案固化为：

1. 可审查的结构化设计文档（16 份）；
2. 可机器校验的公共契约（21 个 Schema + 正/反示例）；
3. 可执行的开发工具（`aes-dev`，负责契约、文档链接、架构、里程碑、追溯模型校验）；
4. 契约测试套件（`tests/contract`）；
5. Monorepo 最终骨架（按方案第 6 节）；
6. 后续 S1—S13 的明确验收条件（`MILESTONES.md`）；
7. 独立只读审查结果与阶段报告。

S0 严格遵循最终方案，不缩减、不改写为 MVP，不创建后续需要推翻的临时实现。

## 2. 权威依据与文档优先级

本阶段唯一权威基线为：

```text
docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md
```

仓库当前无已接受 ADR（`docs/adr/` 为空），故无 ADR 冲突。本阶段将建立 ADR 目录并记录
“采纳最终方案为最高基线”的已接受决策（ADR-0001），同时登记当前无 ADR 冲突的审计结论。

## 3. 交付清单

### 3.1 设计文档（16 份）

```text
PRODUCT-REQUIREMENTS.md
SYSTEM-ARCHITECTURE.md
DOMAIN-MODEL.md
BOOK-KERNEL-DESIGN.md
EVIDENCE-MODEL.md
EXPERIMENT-MODEL.md
STANDARDS-MODEL.md
SKILLS-ARCHITECTURE.md
ADAPTER-ARCHITECTURE.md
STORAGE-MODEL.md
SECURITY-MODEL.md
UPDATE-MODEL.md
COMPATIBILITY-MATRIX.md
TEST-STRATEGY.md
MILESTONES.md
AGENTS.md
```

全部文档均置于 `docs/architecture/` 与仓库根（`AGENTS.md`、`MILESTONES.md`），
内容为最终方案的结构化展开，不引入方案之外的新范围，不删除方案既有能力。

### 3.2 公共契约（21 个 Schema）

存放于 `schemas/*.schema.yaml`（JSON Schema draft 2020-12），每个 Schema 配
一个有效示例（`schemas/examples/valid/`）与一个无效示例（`schemas/examples/invalid/`）。

```text
rule.schema.yaml
profile.schema.yaml
evidence.schema.yaml
source-snapshot.schema.yaml
source-block.schema.yaml
knowledge-atom.schema.yaml
experiment-manifest.schema.yaml
experiment-result.schema.yaml
rule-candidate.schema.yaml
standard-rule.schema.yaml
project-inventory.schema.yaml
validation-result.schema.yaml
evaluation-dataset.schema.yaml
evaluation-result.schema.yaml
workflow-definition.schema.yaml
skill-manifest.schema.yaml
adapter-capability.schema.yaml
project-lock.schema.yaml
update-bundle.schema.yaml
compatibility-manifest.schema.yaml
migration-plan.schema.yaml
```

### 3.3 目录骨架

按最终方案第 6 节建立：`docs/adr/`、`schemas/`、`packages/`（18 个模块包）、
`standards/`、`workflows/`、`skills/`、`adapters/`、`knowledge/`、`experiments/`、
`templates/`、`installer/`、`registry/`、`tests/`、`reports/stages/`、`web/`。

### 3.4 开发工具与测试

```text
packages/aes-dev/            # S0 阶段开发工具（契约/链接/架构/里程碑/追溯校验）
tests/contract/              # 契约测试
```

## 4. 设计决策（均为对基线的展开，不改变最终架构）

1. Schema 采用 JSON Schema draft 2020-12，YAML 序列化，自包含（不使用跨文件 `$ref`），
   保证契约可独立加载与版本化。
2. 模块依赖方向以机器可读清单 `registry/architecture/module-dependencies.yaml`
   固化（按方案第 4 节分层），并作为架构校验的数据源；方向为有向无环图（DAG）。
3. 处理链路以 `registry/architecture/pipelines.yaml` 固化：
   Book → Knowledge → Evidence → Standard → Workflow → Skill → Validator → Project Improvement。
4. 证据等级 E0—E4 与晋升规则直接编码进 `standard-rule.schema.yaml` 的条件约束
   （STABLE 至少 E3；STABLE+MUST 必须 E4），避免契约与文档脱节。
5. `aes-dev` 是独立开发工具包，不属于产品运行时模块；产品运行时模块从 S1 起逐个实现。

## 5. 实施顺序

```text
1. 输出本计划并建立骨架目录
2. 建立 uv workspace 与 aes-dev 包
3. 编写 16 份设计文档
4. 编写 21 个 Schema 与正/反示例
5. 编写契约测试
6. 运行全部验收命令并修复
7. 独立只读 Agent 审查
8. 修复阻断问题并再次验收
9. 生成 S0-RESULT / S0-REVIEW，提交 Commit 与 Tag
10. 停止并询问是否进入 S1
```

## 6. 验收命令（全部要求退出码 0）

```bash
uv sync
uv run pytest tests/contract
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

验收条件（与任务书一致）：

1. 全部 Schema 可以加载；
2. 正确示例通过；
3. 错误示例被拒绝；
4. 模块依赖方向无循环；
5. Book Kernel 是核心架构组成；
6. `ai-agent-book` 的处理链路被完整设计；
7. 所有后续阶段有明确验收条件；
8. 没有将产品降级为 MVP；
9. 独立审查没有阻断问题；
10. 所有验收命令退出码为 0。

## 7. 审查计划

1. 使用独立只读 Agent 对文档完整性、Schema 契约、测试充分性、验收命令结果、
   与基线一致性进行审查；
2. 审查 Agent 不得修改任何文件；
3. 阻断问题必须在本阶段修复并重新验收，不得推迟到 S1。

## 8. 风险与对策

| 风险 | 对策 |
| --- | --- |
| 文档与基线冲突 | 全部文档以基线为准，冲突处显式标注并消除 |
| Schema 约束过松导致无效示例通过 | 契约测试强制无效示例必须失败 |
| 架构依赖方向出现环 | 拓扑排序校验 + 单测双重保证 |
| 后续阶段验收条件缺失 | `validate-milestones` 强制 S1—S13 均有验收标准 |
| 追溯链断裂 | `validate-traceability-model` 强制节点/边/字段齐备 |
