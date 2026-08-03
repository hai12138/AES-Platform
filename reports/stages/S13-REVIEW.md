# S13 阶段独立审查：本地安装、Web UI、更新与正式发行

文档状态：S13 REVIEW
阶段：S13 本地安装、Web UI、更新与正式发行
日期：2026-08-03
审查方式：审查冻结窗口 + Commit 只读副本 + 主流程复核（沿用 S4 起永久禁止审查子 Agent 规则）

## 0. 审查执行说明（如实记录）

### 首次完整验收（冻结前）

1. 完成 S13 实现（aes-api 产品运行时/API/Web UI 后端、Migration 0013、CLI、web/ 前端、测试）。
2. 首次完整验收：全量 1027 passed / 7 skipped / 1 deselected；五项 `aes-dev validate-*` [OK]；前端 lint/typecheck/unit/build 全绿；本地 Release Build + Verify 通过。
3. 提交待审查 Commit `72be7ff`（feat(s13): local installation web ui update and release，69 文件，+6325/-39）。
4. 记录 Git 状态与 Tree Hash：
   - HEAD：`72be7ffa7db1bed29fd9e33f281c96b4181a61d9`
   - Tree Hash：`4270e1babf929620168e87fd4554ed95c10284e0`

### 首轮冻结（发现隔离违规并修复）

5. 冻结窗口内未修改主工作区文件、未写正式 REVIEW、未格式化、未生成构建文件/安装包于主工作区、未创建 Commit/Tag、未执行真实 AES 安装、未启动可访问主工作区的子 Agent。
6. 副本 `aes-review-nhsbb4_m`（--commit 72be7ff，git archive + 主工作区基线）内运行 S13 套件（40 项，排除需 web/dist 的 3 项；web/dist 由同一 Commit 源码在主工作区可复现构建后复制入副本作为审查环境资产）→ 全部通过；回归子集（迁移/S12/S11 契约）全部通过。
7. `verify_isolation` 报告 **1 项主工作区修改**：`tests/integration/test_setup_backup_update.py`（web 资产健康检查在源码模式应接受 NOT_CONFIGURED 的断言修正，属审查发现的测试校正）。如实记录：冻结窗口内主工作区发生变更。
8. 按固定流程退出冻结窗口，在主工作区提交修复 `f0c3899`（fix(s13): web asset health accepts source mode without built dist），并重新冻结。

### 复审冻结

9. 记录 HEAD `f0c3899fc5f6d2b2a5d81131bd4b580b7f6c5ff2`、Tree `a239a25de4383e2f3c1db343669bb9c42bf28459`、工作区干净。
10. 新副本 `aes-review-wovorezj`（--commit f0c3899）内运行 S13 套件 + 回归子集（60 项）→ 全部通过。
11. `verify_isolation.py` → **[OK] review isolation held: workspace unchanged**；退出冻结窗口。
12. 复审结论：BLOCKER 无、WARNING 无（首轮发现的唯一问题是测试断言校正，已修复并复审通过）。

## 1. 审查结论

首轮：**BLOCKER 1 项（隔离违规：冻结期间主工作区测试断言被修改）**——已按流程修复并复审通过。
复审：**BLOCKER 无。WARNING 无。**

## 2. 核对点

### A. 冻结契约

* `git diff 35ea4d5..f0c3899` 仅包含 S13 实现、前端源码、测试、S13-PLAN、uv.lock、pnpm-lock、doc-links 忽略 node_modules 的校验器修正与既有迁移测试头部断言（0012→0013）；schemas/、MILESTONES.md、AGENTS.md、registry/architecture/、docs/architecture/、docs/product/ 零改动；21 个 Schema 不变；无 ADR。

### B. 产品边界

* 未新增核心业务域；无云端/多租户/公网控制台；无自动推送/远程 Release/上传安装包；无遥测；无自动同步书籍/更新规范/修改用户项目。

### C. 安装/首启/Web/备份/更新/发行

* 离线 Setup（0001–0013 Migration + 内置数据 + 诊断）；API 会话/CSRF/CSP/Host/Origin；Backup/Restore 校验与审批；Update Manifest 签名/Checksum 失败即 BLOCKED；Release Build + Verify（signature/checksums 通过，web_asset_hash 可复现）；前端 lint/typecheck/unit/build 全绿。

### D. 数据与迁移

* 0013 升级/降级到 0012/往返/备份测试通过；0001→0013 连续升级验证通过；既有 S2–S12 迁移测试头部断言同步更新为 0013 并全部通过。

## 3. 审查记录位置

- S13-PLAN：`reports/stages/S13-PLAN.md`
- S13-RESULT：`reports/stages/S13-RESULT.md`
- 本审查：`reports/stages/S13-REVIEW.md`
- Release 文档：`reports/releases/V1.0.0-RELEASE-REPORT.md`、`V1.0.0-COMPATIBILITY.md`、`V1.0.0-INSTALLATION-ACCEPTANCE.md`
