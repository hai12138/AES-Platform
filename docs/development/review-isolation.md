# 独立审查隔离机制（REVIEW ISOLATION）

文档状态：S2 REQUIRED
适用：自 S2 起的全部阶段独立只读审查

## 1. 背景与要求

S1 阶段独立审查 Agent 曾发生越权写入主工作区（S1-REVIEW.md WARNING）。自 S2 起，
独立审查必须通过技术手段保证只读，禁止仅通过提示词声称"只读"。

## 2. 隔离机制（技术手段）

### 2.1 默认方式：只读隔离副本

1. 主开发 Agent 在审查前运行：

   ```bash
   python scripts/review-isolation/create_review_sandbox.py --repo-root <仓库根>
   ```

   该脚本在系统临时目录创建主工作区的隔离副本（排除 `.git`、`.venv`、`__pycache__`、
   `.pytest_cache`、`node_modules` 等易变/生成目录），尽量对副本文件设置只读位，
   并生成主工作区哈希基线 `main_workspace_baseline.json` 存入副本。

2. 审查 Agent 只允许在隔离副本内读取；审查结论输出到标准输出或返回消息；
   禁止对主工作区执行任何写操作。

3. 审查结束后，主开发 Agent 运行：

   ```bash
   python scripts/review-isolation/verify_isolation.py --repo-root <仓库根> --review-root <副本路径>
   ```

   复算主工作区文件清单并与基线比对；任何新增/修改/删除均判定为隔离失败（退出码 1）。
   通过后主开发 Agent 依据审查内容写入正式 `Sx-REVIEW.md`，并记录审查方式与隔离证据。

### 2.2 备选方式

* 无写权限（Shell 写命令、文件编辑、补丁工具均被移除）的审查 Agent 环境；
* 操作系统只读挂载或只读 ACL 容器；
* 完全不在工作区所在机器/容器运行的独立审查。

选用备选方式时，同样必须提供可复现的隔离证据（挂载参数、ACL、环境限制清单）。

### 2.3 本环境的实际约束（S2 实测结论）

* 本 Coding Agent 环境无法可靠地把子 Agent 的写工具（apply_patch、Shell 写命令）
  移除，子 Agent 与主 Agent 共享同一可写工作区；
* S2 实测：即使使用只读副本 + 提示词约束，子 Agent 仍能（且实际发生了）向主工作区
  越权写入（见 `reports/stages/S2-REVIEW.md`）；
* 因此本环境采用第 2.1 节副本方案 + **主流程执行审查**（用户允许的兜底方式第 4 项）：
  主开发 Agent 在完成实现后，只从隔离副本读取并执行核对，不得再写主工作区；
* 若后续环境能够提供受限工具子 Agent（无任何写能力），可恢复子 Agent 审查，
  但隔离校验（`verify_isolation.py`）仍是强制门槛。

### 2.4 强制校验门槛

* 审查开始前：记录基线（sandbox 内 `main_workspace_baseline.json`）；
* 审查结束后：必须运行 `verify_isolation.py`，任何主工作区差异 → 审查作废，
  逐项审计差异并恢复/评估后重审；
* 每阶段 `Sx-REVIEW.md` 必须记录：审查方式、隔离证据（sandbox 路径、verify 输出）、
  审查期间主工作区是否发生任何写入（若发生：完整审计清单与处置）。

## 3. 自动化证明

`tests/security/test_review_isolation.py`：

* 创建隔离副本并断言副本与主工作区物理隔离；
* 模拟审查者在副本内修改/新增/删除文件后，`verify_isolation` 判定主工作区未受影响；
* 平台允许时断言只读副本拒绝写入（Windows 只读属性；POSIX 非 root 用户）。

## 4. 失败处理

* 隔离校验失败：立即中止审查结论采纳，逐项审计主工作区被改动文件，恢复或评估后重审；
* 审查 Agent 拒绝隔离约束：终止该 Agent，改用其他隔离方式或由主流程自行完成审查复核。

## 5. 报告要求

每阶段 `Sx-REVIEW.md` 必须记录：审查方式（本文件 2.1/2.2）、隔离证据（sandbox 路径、
基线哈希、verify 输出）、审查 Agent 是否对主工作区有任何写入（应当为"无"）。
