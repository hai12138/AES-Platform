# S9 阶段独立审查：Runtime Evaluation 和 Semantic Review

文档状态：S9 REVIEW
阶段：S9 Runtime Evaluation 和 Semantic Review
日期：2026-08-02
审查方式：审查冻结窗口 + Commit 只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

### 首轮冻结

1. 完成实现与首次完整验收（828 passed / 7 skipped / 1 deselected）后提交
   待审查 Commit `9181396`（feat(s9): runtime evaluation and semantic review）；
2. 记录 HEAD `9181396`、树哈希 `5e02bbd…`、`git status` 0 变更；
3. 冻结窗口内未修改任何主工作区文件、未写 REVIEW 文档、未生成缓存/JUnit/日志、
   未格式化、未执行 git 写操作、未启动子 Agent；
4. 副本 `aes-review-9xukpd4j`（--commit 9181396）内运行 S9 测试（58 项）→ 全通过；
   冻结契约 diff（654ce51..9181396）零命中 schemas/MILESTONES/AGENTS/registry/docs；
5. `verify_isolation.py` → **[OK]**；退出冻结窗口；
6. 首轮结论：BLOCKER 无、WARNING 无；主流程补充 HTTP/Command Adapter 两项
   验收测试（S9 验收要求），amend 为 `feb5bf2`。

### 复审冻结

7. 记录 HEAD `feb5bf2`、树哈希 `30fcade…`、0 变更；
8. 新副本 `aes-review-udbqfl_6`（--commit feb5bf2）内运行 S9 测试（60 项）→ 全通过；
9. `verify_isolation.py` → **[OK]**；退出冻结窗口；
10. 复审结论：BLOCKER 无、WARNING 无；随后提交 S9-RESULT/S9-REVIEW 并创建
    `aes-s9-accepted` Tag（见 §7）。

## 1. 审查结论

**BLOCKER：无。WARNING：无。**

## 2. 核对点

### A. 冻结契约

* `git diff 654ce51..feb5bf2` 仅限 S9 实现/测试/S9-PLAN/uv.lock；
  schemas/、MILESTONES.md、AGENTS.md、registry/、docs/architecture/、
  docs/product/ 零改动；21 Schema 数量不变；evaluation-dataset（DS-）冻结模式原样。

### B. S5/S9 领域边界

* Evaluation Run/Case Run/Trace/Score/Gate 全部独立表；实验结果不写入
  项目评估表；Runtime Finding 独立于 S8 Static Finding（分表 + 测试断言）；
  S9 不执行实验 Harness 的书籍复现语义。

### C. 执行安全与审批

* 未知项目 NO_EXECUTION；运行强制有效审批（绑定项目指纹 + Dataset 版本 +
  Runtime 配置版本 + 有效期）；过期/指纹变化/版本变化均拒绝；
  命令 argv-only、禁默认 shell=True；环境变量白名单并剔除凭证类；
  超时/输出/Artifact 限制；进程树清理（Windows taskkill /T，如实报告隔离差异）；
  HTTP Adapter 仅 localhost + Readiness + 超时 + 响应上限。

### D. Reset 与状态

* 有状态 Case 定义 Reset；Reset 失败 → ENVIRONMENT_CONTAMINATED 并停止后续
  Case（NOT_EXECUTED）；状态 before/after 前后采集、期望/意外 delta 与哈希；
  运行结束后恢复 fixture 文件，项目指纹回到评估前状态（可复现性）。

### E. Trace/观察/采集

* Trace 顺序确定、输入输出脱敏、事件类型 13 类；Tool 调用检查（禁止/参数/
  顺序/次数/重试/不可重试停止）；RAG Recall/Precision/Citation/泄漏；
  性能指标缺失 → available=False（非 0 伪装）；成本未知价格/缺失 usage →
  UNAVAILABLE 不猜测；Fixture 定价版本化。

### F. 确定性 Scorer 与 Semantic Reviewer

* 14 个 Scorer 全部确定性、不调用模型；缺失观测 → INCONCLUSIVE/NOT_SCORED；
  Scorer ERROR 与项目 FAIL 分离；Semantic Reviewer 仅输出
  COMPLETED/REVIEW_REQUIRED/PROVIDER_ERROR/INVALID_OUTPUT，任何路径不产生
  MUST FAIL；Rubric/Prompt 版本记录；注入文本只作数据；Provider 超时降级。

### G. Gate 与结果

* Gate 8 类型；退出码 0 + Gate 失败 → FAILED（测试覆盖）；MANUAL 未完成不通过；
  NOT_APPLICABLE 不进分母；安全危险服从可触发 FAIL；聚合策略版本化。

### H. 持久化与迁移

* 0009 升级/降级（→0008）/往返/备份测试通过；S1–S8 表零改动；
  Evaluation Run/Case Run/Trace/Score 不可变（同 run_id 幂等）；
  历史不因价格/Scorer 版本变化被改写；大 Trace 受控存储。

### I. 可复现性与性能

* 相同 Fixture+配置重复评估同 run_id、case_counts 一致；CRLF/LF 语义一致；
  性能：15 Case 全量 523ms、峰值内存 1.0MB。

## 3. 修复记录

* 首轮审查后补充：HTTP Adapter（localhost 回环）与 Command Adapter（受控 JSONL
  子进程 + 审批下全量评估）两项验收测试，并入 `feb5bf2`。

## 4. 遗留说明（非阻断）

* Windows 下资源限制与 Linux 容器不等价，已如实标记
  （evaluation_environments.isolation_limited=True）；高风险容器模式在缺少
  可靠隔离时返回 ENVIRONMENT_BLOCKED；
* HTTP/Command Adapter 为受控本地接口；Python SDK/WebSocket/SSE/MCP Adapter
  仅预留接口，未未经安全设计直接 Import 目标项目代码。

## 5. 隔离证据

```text
首轮冻结：HEAD 9181396 / tree 5e02bbd… / status 0
          verify_isolation --review-root aes-review-9xukpd4j → [OK]
复审冻结：HEAD feb5bf2 / tree 30fcade… / status 0
          verify_isolation --review-root aes-review-udbqfl_6 → [OK]
```

## 6. 最终验收

```text
830 passed，7 skipped（Windows 符号链接/Junction 权限），1 deselected（网络）
五项 aes-dev validate-* 全部 [OK]
```

## 7. 复审与 Tag 提交

```text
feat(s9): runtime evaluation and semantic review   （feb5bf2，已复审）
docs(s9): stage reports                            （S9-RESULT/S9-REVIEW）
aes-s9-accepted → 最终文档提交
```
