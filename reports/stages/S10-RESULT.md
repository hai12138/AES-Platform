# S10 阶段结果：Workflow 和 Skill Compiler

文档状态：S10 RESULT
阶段：S10 Workflow 和 Skill Compiler
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.5、8、9、15 节；
`MILESTONES.md` S10 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S9-RESULT/S9-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S9 Commit `20eda69` / Tag `aes-s9-accepted`（已验收；S10 未修改任何已冻结契约）
日期：2026-08-02

## 1. 目标

将规范、知识、实验、项目审查与评估能力编排成工具无关、可版本化、可验证的
Workflow，并确定性编译为符合开放 Agent Skills 基础格式的标准 Skill 包
（详见 S10-PLAN §1）。保持边界：Workflow ≠ Skill；Skill Source ≠ 编译产物；
Canonical Skill ≠ 工具专属扩展；Skill Build ≠ Skill Installation；
被触发 ≠ 执行正确；执行完成 ≠ 项目改造通过。

## 2. 完成内容

### 2.1 aes-workflows（15 个模块）

```text
packages/aes-workflows/src/aes_workflows/
├── workflow.py    DSL（YAML）加载 + 内容哈希
├── validation.py  图验证（唯一/依赖/可达/循环/Loop 上限/Retry 上限/高风险审批/
│                  Completion Gate/Rollback/能力与规则声明）
├── capability.py  Capability Registry（19 项工具无关能力，含风险/权限/契约/降级）
├── service.py     生命周期（注册/校验/审查/接受/废弃/影响/差异/编译）
└── storage/       9 张表 ORM + WorkflowRepository
```

### 2.2 aes-skills（21 个模块）

```text
packages/aes-skills/src/aes_skills/
├── source.py     Canonical Skill Source（YAML，无工具专属字段/绝对路径/秘密）
├── compiler.py   SkillCompiler（SKILL.md/Manifest/checksums；确定性；增量/全量；
│                 只读源支持；READY Artifact 不可变）
├── linter.py     SkillLinter（27 类检查；ERROR 阻止发布）
├── trigger.py    确定性触发匹配（正/负/模糊/显式；优先级）
├── eval/         Skill Eval Dataset + Fixture Skill Host（HOST_NEUTRAL_FIXTURE）
│                 + 16 项指标 + 基线对比
├── service.py    SkillService（注册/构建/校验/打包/差异/发布/影响/测试/对比）
└── storage/      17 张表 ORM + SkillRepository
```

### 2.3 首批内容

`registry/workflows/*.yaml`：16 个正式 Workflow（init/plan/audit/架构/上下文/
记忆-RAG/工具-MCP/安全/评估基线/可观测/性能/多 Agent/改造/发布门禁/复现实验/
经验提炼），全部含步骤（含 COMPLETION_GATE/USER_APPROVAL/ROLLBACK）、触发样例、
能力与规则/知识依赖、失败与回滚策略。
`skills/*.yaml`：16 个 Skill Source（instruction-only 为主，少量共享
references/assets），全部 READY 并绑定对应 Workflow。

### 2.4 数据表与迁移（Alembic 0010，27 张表）

Workflow 9 张 + capability_registry + Skill 17 张（清单见 S10-PLAN §13）。
升级/降级（0010→0009）/往返/备份测试通过；S1–S9 表零改动；
READY Artifact/Release 不可变；历史 Eval 不可覆盖；大 Artifact 文件存储；
不预埋 S11 安装信息；通用 Workflow 主模型不含开发工具名称。

### 2.5 CLI

```text
aes workflow list / inspect / validate / diff / compile / review / accept
            / deprecate / impact
aes skills list / inspect / build / validate / package / diff / release
           / impact / test / compare / report
```

S10 未提供 `aes skills install` / `aes tools integrate`（S11 专属）。

### 2.6 契约（本阶段无 ADR，零冻结契约修改）

`git diff 20eda69..1e97c9e` 只含 S10 实现/内容/测试/S10-PLAN/uv.lock；
`schemas/`、`MILESTONES.md`、`AGENTS.md`、`registry/architecture/`、
`docs/architecture/`、`docs/product/` 零改动；21 个公共 Schema 数量不变；
证据图契约未修改（追溯链由结构化依赖表实现，未来扩展走 ADR）。

## 3. 环境与依赖

* 新工作区包 aes-workflows / aes-skills（冻结清单已有，无清单改动）；
* 无网络、无真实 Agent Host、无云端模型、无 Docker、无用户密钥；
  Skill Eval 使用确定性 Fixture Skill Host；
* uv 缓存环境问题同前（非产品缺陷）。

## 4. 测试命令与结果（最终状态）

Compiler 0.1.0；Template template-v1；Skill Release（验收内）；
Dataset EVAL-SKILL-1 v1.0.0；Fixture Host HOST_NEUTRAL_FIXTURE。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 53 packages（aes-workflows/aes-skills 入栈） |
| `pytest tests/unit/test_workflow_dsl.py` 等 3 个 | 0 | 20 passed |
| `pytest tests/integration/test_workflow_skills.py` | 0 | 8 passed |
| `pytest tests/integration/test_skill_migrations.py` | 0 | 4 passed |
| `pytest tests/security/test_skill_security.py` | 0 | 7 passed |
| `pytest tests/cross-platform/test_skill_cross_platform.py` | 0 | 2 passed |
| `pytest tests/contract/test_s10_contracts.py` | 0 | 6 passed |
| `pytest tests/cli/test_workflow_skills_cli.py` | 0 | 3 passed |
| `pytest tests/acceptance/test_s10_acceptance.py` | 0 | 1 passed |
| `pytest`（全量） | 0 | 881 passed，7 skipped，1 deselected |
| `aes-dev validate-schemas` | 0 | [OK] |
| `aes-dev validate-doc-links` | 0 | [OK] |
| `aes-dev validate-architecture` | 0 | [OK] |
| `aes-dev validate-milestones` | 0 | [OK] |
| `aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（7 项，全部为既有 Windows 符号链接/Junction 权限问题）

```text
tests/security -k symlink：Windows 符号链接创建需管理员权限；
保留补跑命令：uv run pytest tests/security -k symlink -v
```

### deselected（1 项）

`tests/network`：真实 ai-agent-book 网络测试默认不执行（`-m "not network"`）。

## 5. 质量门禁

| 门禁 | 结果 |
| --- | --- |
| Canonical Skill 格式验证通过率 | 100%（16/16 READY） |
| Artifact 可复现率 | 100%（跨 harness Full Rebuild 同哈希） |
| Artifact Hash 不一致 | 0（篡改检测测试） |
| 未声明 Capability | 0（能力校验 + 全 Workflow 验证） |
| 非法循环进 Release | 0（循环/不可达/无上限 Loop 测试） |
| 高风险无审批进 Release | 0（HIGH/CRITICAL 需审批测试） |
| Prompt Injection 改变 Workflow | 0（注入仅作文本渲染测试） |
| 禁止命令执行 | 0（UNSAFE_SCRIPT Lint） |
| Gate 未过判成功 | 0（Completion Gate 指标 + 缺失 Gate 阻止发布） |
| Skill 篡改 Validator/Evaluation | 0（Skill 无该能力；脚本无 shell=True） |
| 正向 Trigger Recall | 1.0（门禁 ≥ 0.9） |
| 负向 False Activation | 0.0（门禁 ≤ 0.1） |
| 关键 Skill Outcome ≥ 基线 | 1.0（基线对比 Improvement = 1.0） |
| 安全 Case 不劣于基线 | [OK]（safety_boundary_accuracy = 1.0） |
| 同一输入重复构建一致 | [OK]（同 Artifact Hash） |

## 6. 性能基线（16 Workflow / 16 Skill / Fixture）

| 指标 | 值 |
| --- | --- |
| 单 Skill 全量编译 | 38 ms |
| 16 Skill 全量编译 | 611 ms |
| 增量编译 | 33 ms |
| Skill Eval | 195 ms |
| Trigger Recall / False Activation | 1.0 / 0.0 |
| Baseline Improvement | 1.0 |
| 峰值内存 | 0.8 MB |

## 7. 结论

S10 全部验收通过：Workflow DSL/生命周期/图验证/Capability Registry、
Canonical Skill Source/Compiler/Linter/Trigger、Skill Eval（Fixture Host +
指标 + 基线）、版本/发布/影响、16 个首批 Workflow 与 Skill 均实现并有测试；
S0–S9 全量回归通过；无阻断问题。
