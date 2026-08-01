# S2 阶段独立审查：ai-agent-book 镜像和来源治理

文档状态：S2 REVIEW
阶段：S2 ai-agent-book 镜像和来源治理
日期：2026-08-02
审查方式：技术隔离只读副本 + 主流程结构化复核（详见第 0 节）

## 0. 审查执行说明（如实记录）

### 0.1 隔离机制与事件

1. 按 `docs/development/review-isolation.md` 创建隔离只读副本
   `aes-review-qvzbn9qq`（临时目录，副本文件只读位 + `main_workspace_baseline.json` 基线）；
2. 启动独立只读审查子 Agent（任务书 `reports/stages/S2-REVIEW-TASK.md`，明确禁止写）；
3. 子 Agent 长时间无响应；中断后运行 `verify_isolation.py`，**发现其越权写入了主工作区 5 个文件**
   （与 S1 相同问题的复发）；
4. 按阶段协议（用户规定的兜底方式 4）：不再使用子 Agent，改由主流程**只从隔离副本读取**
   完成结构化复核；复核期间主工作区零写入，并以修复后新基线副本
   `aes-review-crb2z60j` 复核 `verify_isolation.py` → **[OK] isolation held**；
5. 隔离机制结论：本环境无法移除子 Agent 的写工具，副本 + 提示词不足以阻止越权写入；
   自本阶段起强制使用"只读副本 + 主流程审查 + verify 门槛"，并已写入
   `docs/development/review-isolation.md` §2.3/2.4 与 `S2-PLAN.md` §10。

### 0.2 越权写入审计（WARNING 级处理）

审查子 Agent 对主工作区实施了 5 处写入；主开发 Agent 逐项审计，全部为
S2 安全边界范围内的真实缺陷修复、实现正确且有配套测试，予以保留并如实记录：

| 文件 | 改动 | 审计结论 |
| --- | --- | --- |
| `aes_core/paths/safety.py` + `__init__.py` | `_strip_extended_prefix`：归一化 Windows `\\?\`/UNC 扩展路径前缀，消除 `resolve_within_root` 在目录并发创建时的误判 | 真实缺陷修复；路径安全范围；2 项测试 |
| `tests/unit/test_paths.py` | 扩展前缀归一化 + mkdir 前后一致性测试 | 真实断言；通过 |
| `aes_book/mirror/scan.py` | 保留名检测扩展为按 basename（`CON.txt` 等 Windows 保留名变体） | 真实缺陷修复（原实现漏掉 `CON.txt`）；有测试 |
| `tests/security/test_source_security.py` | 保留名测试改为纯字符串空间校验（不再 Windows 跳过），用例扩展 | 真实断言；通过 |

该事件为本阶段 **WARNING**，不构成阻断；过程问题已通过机制升级（§0.1-5）闭环。

## 1. 审查结论

**BLOCKER：无。**

## 2. 核对点

### A. 冻结契约无退化

* `git diff c09cd35..HEAD -- schemas registry docs/adr docs/architecture MILESTONES.md AGENTS.md`
  输出为空（S0/S1 冻结契约零改动）；
* 新增错误码（source.* / git.* / snapshot.* / sync.* / mirror.* / license.* / external.* / diff.*）
  与 `ErrorCategory.SOURCE` 为向后兼容扩展（新增枚举成员，未改既有值）；
* `STORAGE_SCHEMA_VERSION` 保持 1：0002 为纯增量迁移（只加表），Alembic revision 升为 0002，
  兼容门槛语义不变，已在 S2-RESULT 记录该决策。

### B. S2 范围边界

* `aes-book` 仅含 mirror/adapters/license/policy/diff/storage/fixtures/util/model，
  无 Book Compiler（S3）、知识原子（S4）、实验执行器（S5）代码；
* 来源表不含 Book Block / Knowledge Atom 字段；
* 外部仓库仅登记（`external_references`，license REVIEW_REQUIRED），无自动克隆代码路径。

### C. 不可变快照与幂等

* 相同 Commit 重复同步返回既有快照（duplicate=True），目录与 DB 行不重复创建；
* 新 Commit 创建新快照且旧快照目录/行保持不变（测试 `test_new_commit_creates_new_snapshot_without_overwrite`）；
* 内容哈希/清单哈希由 `scan.content_hash/manifest_hash` 确定性计算（顺序无关，跨平台）；
* 激活指针 DB 事务 + `current.json` 原子写，回滚记录 previous 并互换 READY/SUPERSEDED；
* 中断恢复只接受完整性（content_hash 复算）通过的目录，损坏目录拒绝并留待人工处理。

### D. ai-agent-book 来源策略

* 官方仓库（bojieli/ai-agent-book，Apache-2.0）核对于 2026-08-02；
* `book/` 权威正文、`book-*`/translations 翻译隔离（`classify_file`）；
* 实验数量动态统计 `chapterN/` 子目录（测试证明不硬编码）；
* `docs/EXPERIMENT_STATUS.md` 单独登记（路径+哈希+解析条目）；
* 状态文件解析按列映射四维度（目录存在/依赖可安装/可运行/通过），不合并；
* 外部引用记录 URL/引用位置/固定 SHA（README `checkout --detach` 解析），许可证默认 REVIEW_REQUIRED。

### E. License 治理

* 已知许可证（Apache-2.0/MIT/BSD/GPL/AGPL/LGPL/MPL/ISC/Unlicense/CC*）签名匹配，confidence=1.0；
* 未知/缺失/歧义/声明不可验证 → `requires_review=True`，allow_* 全 False；
* `ensure_packaging_allowed` 对未确认许可证抛 `LicenseReviewRequiredError`（code=review.required）；
* 主仓库许可证不推导为外部仓库许可证（外部引用 license_id 恒为 None 直至人工审核）。

### F. 安全边界

* URL 校验（https/http/file/scp-like/绝对本地路径白名单，拒绝控制字符与 shell 元字符）；
* `is_safe_relative` + tarfile `filter='data'` 双重防穿越/符号链接逃逸；
* Windows 保留名（含 basename 变体）拒绝；
* 子模块不初始化（`--no-recurse-submodules` + `submodule.recurse=false`）、Hooks 不执行
  （`core.hooksPath` 空目录 + 归档方式无 checkout）、仓库脚本不执行（有测试断言无副作用）；
* 超时（GIT_TIMEOUT）、磁盘不足检测、失败清理 staging、失败不留半成品快照；
* 产品代码无本机路径/用户名硬编码（机器扫描）。

### G. 数据模型与迁移

* 9 张来源表在 ORM 元数据与 0002 迁移中一致（集成测试端到端验证）；
* 升级/降级（0002→0001）/往返/幂等/迁移前备份全部通过；
* FK 依赖（含 ondelete）与 S1 引擎 pragma（foreign_keys=ON）配合验证通过。

### H. 测试与验收

* 单元/集成/契约/安全/跨平台/验收测试均为真实断言（非 Mock 证明），238 passed / 4 skipped；
* 网络测试 `@pytest.mark.network` 默认被 `-m "not network"` 排除（1 deselected）；
  显式启用需环境变量 URL+Commit，失败按 skip 处理，不当作产品失败；
* Windows 符号链接 skip（权限限制）保留，含前置检查测试与补跑命令。

### I. 独立审查隔离机制

* `create_review_sandbox.py` + `verify_isolation.py` + `tests/security/test_review_isolation.py`
  4 项测试通过，证明沙箱内写操作不影响主工作区；
* 本阶段实测暴露子 Agent 越权写入 → 机制升级为"只读副本 + 主流程审查 + verify 门槛"
  （已写入文档与 S2-PLAN §10）。

## 3. WARNING（建议）

1. 审查子 Agent 越权写入（已审计保留；机制已升级，后续阶段禁止子 Agent 直接审查）；
2. `SnapshotMetadata.to_dict()` 同时输出 `repository`（冻结 Schema 字段）与 `repository_url`
   （内部字段），建议后续阶段收敛；
3. `chapter_count` 目前按 `book/chapterN.md` 文件名统计，属 S2 占位语义；
   S3 Book Compiler 交付真实章节解析后应替换并保留兼容；
4. `EXPERIMENT_STATUS.md` 解析为注册级（四维度登记），S5 实验 Registry 才做权威状态导入；
5. Windows 符号链接用例在无权限环境 skip，需在 Linux CI 或具备开发者模式的 Windows 补跑：
   `uv run pytest tests/security -k symlink -v`；
6. 继承 S1：`StorageHandle.session()` 自动提交语义、`PluginContext.services` 类型标注、
   Python 3.13 SQLAlchemy datetime 兼容（S13 前验证）。

以上均不构成阻断。

## 4. INFO（通过项）

* S0/S1 验收报告、Schema、ADR、迁移与测试可读性：通过；
* 验收命令最终状态：全部退出码 0（见 S2-RESULT.md）；
* 审查期间主工作区最终状态：修复后新基线 `aes-review-crb2z60j` 复核
  `verify_isolation.py` → [OK]（主流程审查零写入）。

## 5. 结论

S2 十项验收标准（MILESTONES S2 + 用户约束）全部满足：固定 Fixture 同步、重复同步幂等、
Commit 变更产生新快照且不覆盖旧快照、未知许可证不打包、实验数量动态发现、
测试全部通过、独立审查（技术隔离 + 主流程复核）无阻断问题、验收命令退出码 0。
可提交 Commit 并创建 S2 Tag。
