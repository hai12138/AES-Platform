# S8 阶段独立审查：Project Inspector 和静态 Validator

文档状态：S8 REVIEW
阶段：S8 Project Inspector 和静态 Validator
日期：2026-08-02
审查方式：审查冻结窗口 + Commit 只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

### 首轮冻结

1. 完成实现与首次完整验收（760 passed / 7 skipped / 1 deselected）后提交
   待审查 Commit `cd56aaa`（feat(s8): project inspector and static validator）；
2. 进入审查冻结窗口：记录 HEAD `cd56aaa`、树哈希 `8832cdf…`、`git status` 0 变更；
3. 窗口内未修改任何主工作区文件、未写 REVIEW 文档、未生成缓存/JUnit/日志、
   未格式化、未执行 git 写操作、未启动子 Agent；
4. 用 `create_review_sandbox.py --repo-root D:\product\AES-Platform --commit cd56aaa`
   构建只读副本 `aes-review-qlvt0tc4`（git archive，物理隔离，不含 .venv）；
5. 副本内以 PYTHONPATH 指向副本 src 运行 S8 测试（53 项）→ 全部通过；
   冻结契约 diff（cca3bc5..cd56aaa）零命中 schemas/MILESTONES/AGENTS/registry/docs；
6. `verify_isolation.py` → **[OK]**（主工作区零变化）；退出冻结窗口；
7. 首轮结论：BLOCKER 无、WARNING 无；主流程识别到 `--changed-only` 为空操作
   的设计缺口（未实现增量差异报告），按阶段协议修复：全规则重算 + 文件级增量
   差异报告（保证依赖规则不漏检），amend 为 `06a6551`。

### 复审冻结

8. 复审冻结窗口：记录 HEAD `06a6551`、树哈希 `3799b3f…`、0 变更；
9. 新副本 `aes-review-kp_fa0ot`（--commit 06a6551）内运行 S8 测试 → 全部通过；
10. `verify_isolation.py` → **[OK]**（主工作区零变化）；退出冻结窗口；
11. 复审结论：BLOCKER 无、WARNING 无；随后提交 S8-RESULT/S8-REVIEW 并创建
    `aes-s8-accepted` Tag（见 §7）。

## 1. 审查结论

**BLOCKER：无。WARNING：无。**

## 2. 核对点

### A. 冻结契约

* `git diff cca3bc5..06a6551` 变更仅限 S8 实现/测试/S8-PLAN/uv.lock；
  schemas/、MILESTONES.md、AGENTS.md、module-dependencies.yaml、
  evidence-edges.yaml、docs/architecture/、docs/product/ 零改动；
* 21 个公共 Schema 数量不变；project-inventory/validation-result/project-lock
  冻结 Schema 原样保留；validate-schemas/architecture/milestones/traceability [OK]。

### B. 范围边界

* 新代码 0 命中 S9/S10/S11 符号（SkillCompiler/MCPAdapter/RuntimeEvaluation）；
  无项目代码执行、无 Import、无依赖安装、无 Git Hooks、无网络、无自动修复、
  无 Worktree 改造；无法确定的语义问题返回 REVIEW_REQUIRED。

### C. 安全边界

* 路径穿越/符号链接/Junction 逃逸在 FileInventory 层拒绝；Windows 保留名跳过；
  超大文件/数量/深度/总量限制；二进制与无效 UTF-8 标记；`.env`/私钥等敏感文件
  只记录存在性与哈希；秘密值经 find_secrets 脱敏，报告与 Evidence 无明文泄漏；
  HTML 转义项目文本；SARIF 仅相对 URI；Prompt Injection 文本仅作数据。

### D. Detector 与 Inventory

* 20 个 Detector 独立注册、独立版本、失败隔离（UNKNOWN 诊断不中断扫描）；
  RAG/多 Agent 等复杂能力要求多信号组合，不凭单一关键词/依赖包判定；
  Inventory 版本化、无绝对路径、可比较、含 Detector 版本与内容指纹；
  Capability Graph 边有静态证据、无悬空节点、与 Evidence Graph 逻辑分离。

### E. Standard Resolution 与 Applicability

* 优先级 lock→project.yaml→用户→激活 Release；无 Release 明确报错；
  每次审计记录实际版本与标准指纹；Profile 未启用规则不检查（不适用≠PASS）；
  前置条件无法判断→REVIEW_REQUIRED；过期豁免不生效；EXEMPTED 绑定有效豁免。

### F. Validator 与 Finding

* Validator 显式声明 supported_rule_ids；缺失 Validator→NOT_CHECKED；
  REVIEW_REQUIRED 不计 FAIL；NOT_CHECKED 不计 PASS；Validator 崩溃→ERROR 单规则隔离；
  文件/行号来自真实扫描；Evidence 限长、脱敏、哈希随内容变化；
  修复建议与规则版本匹配；阻断 MUST FAIL→总体 FAILED。

### G. 评分与报告

* MUST/SHOULD 分离、Coverage、Review/NotChecked/Errors、Overall（版本化）；
  五格式报告全部生成并通过结构断言；SARIF AES Rule ID + 相对 URI + 行列一致；
  HTML 纯本地静态、内容转义；报告失败不影响原始 Audit。

### H. 持久化与迁移

* 0008 升级/降级（→0007）/往返/备份/回滚测试通过；S1–S7 表零改动；
  Audit/Finding/历史报告不可变（重复审计同 audit_id 幂等）；
  文件正文不无界入库；不把 S9 Runtime Result 混入静态 Finding 表。

### I. 可复现性与性能

* 相同项目+相同版本重复审查 audit_id 与 findings 完全一致；CRLF/LF、BOM、
  Windows 保留名有测试；性能基线：45 文件 inspect 561ms / audit 167ms /
  峰值内存 1.0MB。

## 3. 修复记录

* 首轮审查后修复：`--changed-only` 由空操作改为全规则重算 + 文件级增量差异报告
  （changed_files/changed_file_count/changed_only 进入审计记录），
  保证"Changed-only 不得漏掉受依赖关系影响的规则"。

## 4. 遗留说明（非阻断）

* `aes project lock` 使用路径参数（锁文件必须写入项目目录）；project-id 仅用于
  查询类命令；已在本阶段 RESULT 中说明；
* Deterministic 规则检查基于静态信号组合，动态注入超时/授权等场景返回
  REVIEW_REQUIRED 而非强行判定。

## 5. 隔离证据

```text
首轮冻结：HEAD cd56aaa / tree 8832cdf… / status 0
          verify_isolation --review-root aes-review-qlvt0tc4 → [OK]
复审冻结：HEAD 06a6551 / tree 3799b3f… / status 0
          verify_isolation --review-root aes-review-kp_fa0ot → [OK]
```

## 6. 最终验收

```text
761 passed，7 skipped（Windows 符号链接/Junction 权限），1 deselected（网络）
五项 aes-dev validate-* 全部 [OK]
```

## 7. 复审与 Tag 提交

```text
feat(s8): project inspector and static validator   （06a6551，已复审）
docs(s8): stage reports                            （S8-RESULT/S8-REVIEW）
aes-s8-accepted → 最终文档提交
```
