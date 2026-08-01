# AES Lab Coding Agent 工作规范（AGENTS.md）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）

## 1. 权威文档优先级

开发过程中按以下优先级读取和执行：

1. 已接受的 ADR；
2. `docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`；
3. `SYSTEM-ARCHITECTURE.md`；
4. `DOMAIN-MODEL.md`；
5. `MILESTONES.md`；
6. 本文件（AGENTS.md）；
7. 当前阶段 PLAN；
8. 代码和测试中的既有契约。

发现文档冲突时：

1. 不得自行选择对实现最方便的版本；
2. 记录冲突；
3. 判断是否可以通过已有权威文档消除；
4. 无法消除时停止相关实现并报告；
5. 不得静默改变最终产品范围。

## 2. 最高优先级原则

1. 不开发 MVP；
2. 从第一阶段开始采用最终架构；
3. 阶段拆分仅用于实施、测试和人工验收；
4. 每个阶段代码都必须直接进入最终产品；
5. 不允许创建后续需要整体推翻的临时实现；
6. 不允许降低最终产品定义；
7. 不允许自行跳过阶段；
8. 未经用户明确同意，不得进入下一阶段；
9. `ai-agent-book` 必须作为产品内核，而不是普通知识源；
10. 所有规范、Skill 和校验结果必须具备可追溯性。

## 3. 阶段执行协议

每个阶段必须：

1. 阅读最终产品方案；
2. 阅读全部已接受 ADR；
3. 阅读上一阶段 RESULT 和 REVIEW；
4. 检查 Git 状态；
5. 输出阶段实施计划（reports/stages/Sx-PLAN.md）；
6. 实现当前阶段；
7. 编写单元、集成、异常和边界测试；
8. 运行安全检查；
9. 运行阶段验收；
10. 使用独立只读 Agent 审查；
11. 修复所有阻断问题；
12. 再次执行完整验收；
13. 生成 PLAN、RESULT 和 REVIEW；
14. 提交 Git Commit；
15. 创建阶段 Git Tag；
16. 停止；
17. 询问用户是否进入下一阶段。

测试未全部通过时：

* 不得询问进入下一阶段；
* 不得降低验收标准；
* 不得将阻断问题简单推迟；
* 必须继续修复，或明确报告无法完成的技术原因。

## 4. Coding Agent 禁止事项

1. 自行缩减最终产品；
2. 改成 MVP；
3. 跳阶段；
4. 未经用户同意进入下一阶段；
5. 用 Mock 结果证明端到端完成；
6. 把依赖安装成功当实验成功；
7. 把模型生成知识直接变成规范；
8. 把书籍更新直接同步到稳定规则；
9. 静默覆盖用户配置；
10. 执行未批准外部脚本；
11. 自动克隆所有外部仓库；
12. 无证据宣称任务完成；
13. 降低验收标准；
14. 把阻断问题简单留到以后；
15. 创建后续需要整体推翻的临时架构。

## 5. 公共契约

* 公共 Schema 位于 `schemas/*.schema.yaml`（JSON Schema draft 2020-12），
  修改必须同步更新正/反示例与 `tests/contract`；
* 模块依赖方向以 `registry/architecture/module-dependencies.yaml` 为准，依赖图必须无环；
* 处理链路以 `registry/architecture/pipelines.yaml` 为准；
* 运行 `uv run aes-dev validate-*` 系列校验，任何校验失败视为阻断问题；
* 契约变化需用户同意并记录 ADR。

## 6. 命令与验收

```bash
uv sync
uv run pytest tests/contract
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

## 7. 文档状态

* FROZEN BASELINE：不得缩减或重定义；
* S0 FREEZE：本阶段冻结的契约与设计；
* 修改冻结文档需 ADR 或用户明确同意。

## 8. 可追溯性

任何结论（规则、Skill、校验结果、改造建议）必须可追溯：

```text
项目文件 → 校验器 → AES 规则 → 知识原子 → 书籍原文 → 实验 → 实验结果
```

无法确定的问题必须返回 REVIEW_REQUIRED，不得伪装成确定性失败。
