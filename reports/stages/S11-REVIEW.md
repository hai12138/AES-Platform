# S11 阶段独立审查：MCP Server 和开发工具 Adapter

文档状态：S11 REVIEW
阶段：S11 MCP Server 和开发工具 Adapter
日期：2026-08-02
审查方式：审查冻结窗口 + Commit 只读副本 + 主流程复核（沿用 S4 起永久禁止审查子 Agent 规则）

## 0. 审查执行说明（如实记录）

### 首次完整验收（冻结前）

1. 完成 S11 实现（aes-mcp / aes-adapters / Migration 0011 / CLI / 测试）。
2. 首次完整验收：全量 936 passed / 7 skipped / 1 deselected；五项 `aes-dev validate-*` 全部 [OK]。
3. 提交待审查 Commit `22fc203`（feat(s11): mcp server and coding agent adapters，61 文件，+9161/-31）。
4. 记录 Git 状态与 Tree Hash：
   - HEAD：`22fc20325ab8426d596b8bf5fd08b0a09acdb40d`
   - Tree Hash：`3e34a7932c5fdbd550d019439cef5c8a8cd9d348`
   - `git status --porcelain`：空（工作区干净）。

### 冻结窗口

5. 冻结窗口内未修改主工作区任何文件、未写正式 REVIEW 文档、未格式化、未生成 JUnit/日志/缓存/临时产物于主工作区、未创建 Commit/Tag、未执行真实开发工具安装或配置修改、未启动可访问主工作区的子 Agent。
6. 从 Commit 创建独立副本：
   - `scripts/review-isolation/create_review_sandbox.py --repo-root D:\product\AES-Platform --commit 22fc203`
   - 副本：`C:\Users\董志海\AppData\Local\Temp\aes-review-ll7n01lr`（git archive 干净内容 + 主工作区哈希基线 `main_workspace_baseline.json`）。
   - 副本环境：从主环境复制 venv 并将 15 个 `_editable_impl_*.pth` 重写到副本源码路径，验证 `aes_mcp`/`aes_adapters` 导入指向副本（无网络、无真实工具）。
7. 副本内审查测试：
   - S11 套件（56 项：模型/工具/资源/提示词/迁移/Adapter 编译/集成引擎/STDIO+HTTP 传输/安全/验收/契约/跨平台）→ 全部通过。
   - S10 回归子集（test_migrations / test_skill_migrations / test_workflow_skills / test_evaluation_migrations / test_standards_migrations / S10 contracts / S10 acceptance）→ 全部通过。
8. `verify_isolation.py --repo-root D:\product\AES-Platform --review-root <副本>` → **[OK] review isolation held: workspace unchanged**。
9. 审查结论：首轮 **BLOCKER 无，WARNING 无**，无需主工作区修复，因此不产生新 Commit/第二轮冻结（固定流程中“修复→新 Commit→复审”仅在存在阻断项时触发）。

## 1. 审查结论

**BLOCKER 无。WARNING 无。**

## 2. 核对点

### A. 冻结契约

* `git diff 5f82e4a..22fc203` 仅包含 S11 实现、测试、S11-PLAN、uv.lock 与既有迁移测试头部断言（0010→0011）；schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、docs/product/ 零改动；21 个 Schema 数量不变；证据图契约未修改；无新增 ADR。

### B. S10/S11/S12 边界

* 16 个 Canonical Skill 仍为只读源；Adapter 编译不修改 Canonical（字节级比对测试通过）。
* S11 新增 `aes skills install` / `aes tools integrate`（§36 要求）；S10 遗留边界测试仍通过（无参数调用退出码非 0）。
* 未实现 S12 项目自动迁移/整改；未实现 S13 安装器/Web UI/自动更新/正式发行。

### C. MCP 协议与传输

* SDK 2.0.0 双协议（2025-11-25 / 2026-07-28）握手验证通过；Tasks 状态 `UNSUPPORTED_BY_SDK`。
* STDIO 子进程逐行校验 stdout 为 JSON-RPC（无日志污染）；HTTP 拒绝非回环绑定、Host/Origin 校验、Token 认证、请求体上限测试通过。

### D. 安全

* 禁止 Tool 集合与参数组合审计通过；路径穿越/Junction 逃逸/Windows 保留名拒绝通过；Managed Block 幂等与用户内容保留通过；Secret 红action 通过；回滚与卸载误删防护通过。

### E. 数据与迁移

* 0011 升级/降级到 0010/往返/备份测试通过；既有 S2–S10 迁移测试头部断言同步更新为 0011 并全部通过。

## 3. 审查记录位置

- S11-PLAN：`reports/stages/S11-PLAN.md`
- S11-RESULT：`reports/stages/S11-RESULT.md`
- 本审查：`reports/stages/S11-REVIEW.md`
