# S10 阶段独立审查：Workflow 和 Skill Compiler

文档状态：S10 REVIEW
阶段：S10 Workflow 和 Skill Compiler
日期：2026-08-02
审查方式：审查冻结窗口 + Commit 只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

### 首轮冻结

1. 完成实现与首次完整验收（881 passed / 7 skipped / 1 deselected）后提交
   待审查 Commit `d778d65`（feat(s10): workflow and canonical skill compiler）；
2. 记录 HEAD `d778d65`、树哈希 `01ceea5…`、`git status` 0 变更；
3. 冻结窗口内未修改任何主工作区文件、未写 REVIEW 文档、未生成缓存/JUnit/日志、
   未格式化、未执行 git 写操作、未启动子 Agent；
4. 副本 `aes-review-2tqxq_pv`（--commit d778d65）内运行 S10 测试 →
   4 项失败；失败根因为 **BLOCKER**：SkillCompiler 用 `shutil.copy2` 复制
   references/scripts/assets，会一并复制源文件的只读属性；只读源（审查副本）
   构建出的 Artifact 无法被增量重建（PermissionError）。
5. 冻结契约 diff（20eda69..d778d65）零命中 schemas/MILESTONES/AGENTS/
   registry/architecture/docs；`verify_isolation` 在审查测试期间保持主工作区
   零变化；审查结论（BLOCKER）先保存于审查记录，未写正式 REVIEW 文档。
6. 退出冻结窗口后，主流程修复：copy 后清除目标只读位（`_make_writable`），
   使只读源可确定性重建 Artifact；`verify_isolation` 如实报告 compiler.py
   变更（该变更即审查后修复）；amend 为 `1e97c9e`。

### 复审冻结

7. 记录 HEAD `1e97c9e`、树哈希 `f8bf970…`、0 变更；
8. 新副本 `aes-review-h6q9feeu`（--commit 1e97c9e）内运行 S10 全部测试
   （51 项）→ 全部通过；
9. `verify_isolation.py` → **[OK]**（主工作区零变化）；退出冻结窗口；
10. 复审结论：BLOCKER 无、WARNING 无；随后提交 S10-RESULT/S10-REVIEW 并创建
    `aes-s10-accepted` Tag（见 §7）。

## 1. 审查结论

首轮：**BLOCKER 1 项**（只读源属性传播导致 Artifact 无法重建）——已修复并复审通过。
复审：**BLOCKER 无。WARNING 无。**

## 2. 核对点

### A. 冻结契约

* `git diff 20eda69..1e97c9e` 仅限 S10 实现/内容/测试/S10-PLAN/uv.lock；
  schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、
  docs/product/ 零改动；21 Schema 数量不变；证据图契约未修改。

### B. S10/S11 边界

* 未写 `.claude/`、`.agents/skills/`、`.github/skills/`；未修改 CLAUDE.md/AGENTS.md；
  未注册 MCP；无 `aes skills install`/`aes tools integrate`（CLI 测试断言不存在）；
  Canonical Skill 不包含具体开发工具名称（扫描测试）。

### C. Workflow DSL 与图验证

* 16 个 Workflow 全部通过校验；Step 依赖/循环/不可达/Loop 上限/Retry 上限/
  高风险审批/Completion Gate/Rollback 均有验证与测试；
  缺失 Gate/非法循环/无上限 Loop/未知能力/缺依赖均被拒绝。

### D. Capability Registry

* 19 项工具无关能力（风险/权限/输入输出契约/降级策略）；Workflow 只声明能力；
  未知能力被拒绝；不出现 Claude/Codex/Copilot 名称。

### E. Skill Compiler 与 Linter

* SKILL.md/manifest/checksums 确定性生成；构建时间不入哈希；固定排序与换行；
  只读源可重建（首轮 BLOCKER 已修复）；增量与 Full Rebuild 同哈希；
  Linter 27 类检查，ERROR 阻止发布；路径逃逸/损坏引用/shell=True/篡改均被检出。

### F. Trigger 与 Skill Eval

* 正/负/模糊/显式触发测试通过；注入文本仅作文本；Fixture Host 确定性、
  无网络无模型、标记 HOST_NEUTRAL_FIXTURE；Trigger Recall 1.0、
  False Activation 0.0、Completion Gate 1.0、Baseline Improvement 1.0。

### G. 版本/发布/影响

* Release 绑定精确 Artifact Hash；影响报告按 change_type 生成；
  已发布 Artifact 不可变；Eval 历史不可覆盖。

### H. 持久化与迁移

* 0010 升级/降级（→0009）/往返/备份测试通过；S1–S9 表零改动；
  Workflow/Skill 版本不可覆盖；Skill Artifact/Release/Eval 记录不可变。

### I. 可复现性与性能

* 跨 harness Full Rebuild 同 Artifact Hash；性能：单 Skill 38ms、全量 611ms、
  增量 33ms、Eval 195ms、峰值内存 0.8MB。

## 3. 修复记录

* 首轮 BLOCKER：SkillCompiler 复制只读源文件时传播只读属性，导致 Artifact
  无法增量重建。修复：`_make_writable` 在 copy2 后清除目标只读位；复审通过。

## 4. 隔离证据

```text
首轮冻结：HEAD d778d65 / tree 01ceea5… / status 0
          副本 aes-review-2tqxq_pv：S10 测试发现 BLOCKER（只读源重建失败）
          verify_isolation（审查测试期间）→ 主工作区零变化
          审查后修复 → verify_isolation 如实报告 compiler.py 变更（主流程修复）
复审冻结：HEAD 1e97c9e / tree f8bf970… / status 0
          verify_isolation --review-root aes-review-h6q9feeu → [OK]
```

## 5. 最终验收

```text
881 passed，7 skipped（Windows 符号链接/Junction 权限），1 deselected（网络）
五项 aes-dev validate-* 全部 [OK]
```

## 6. 复审与 Tag 提交

```text
feat(s10): workflow and canonical skill compiler   （1e97c9e，已复审）
docs(s10): stage reports                           （S10-RESULT/S10-REVIEW）
aes-s10-accepted → 最终文档提交
```
