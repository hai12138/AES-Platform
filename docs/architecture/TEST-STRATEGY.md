# AES Lab 测试策略（TEST STRATEGY）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 15、16、17 节

## 1. 测试分层

```text
tests/
├── unit/          # 单元测试
├── integration/   # 集成测试（SQLite、文件、Provider、Runner）
├── contract/      # 公共契约测试（Schema、架构、里程碑、追溯）
├── acceptance/    # 阶段验收测试
├── security/      # 安全测试
├── cross-platform/ # 三平台测试
└── fixtures/      # 固定 Fixture（项目、书籍、实验）
```

## 2. 各层目标

| 层 | 覆盖 | 关键要求 |
| --- | --- | --- |
| unit | 单函数/单类逻辑 | 快、确定性 |
| integration | 模块间协作与真实存储 | 事务回滚、路径安全、幂等 |
| contract | 公共 Schema 与架构不变量 | 正例通过、反例拒绝、依赖无环 |
| acceptance | 每阶段验收命令与门禁 | 退出码 0、验收标准可复现 |
| security | 越界、注入、签名、凭据 | 见 SECURITY-MODEL.md |
| cross-platform | Windows/Linux/macOS | 安装/更新/回滚/卸载/路径语义 |

## 3. 契约测试规则（tests/contract）

* 每个公共 Schema 可加载（JSON Schema draft 2020-12）；
* 每个 Schema 的正确示例必须通过；
* 每个 Schema 的错误示例必须被拒绝；
* 模块依赖方向无循环（拓扑排序断言）；
* Book Kernel 是核心架构组成（模块清单 + 处理链断言）；
* `ai-agent-book` 处理链完整（Book → … → Project Improvement）；
* 后续阶段（S1–S13）都有明确验收条件；
* 没有将产品降级为 MVP 的表述；
* 追溯模型节点/边/字段齐备。

## 4. 测试数据原则

* 使用固定 Fixture（tests/fixtures/），禁止依赖网络；
* 快照/块/知识/规则测试数据带确定性内容哈希；
* 实验 Fixture 覆盖：源码存在但未通过、部分通过、完全通过、不可复现；
* 项目 Fixture 覆盖多类 Agent 项目（tool/rag/coding/multi-agent 等）；
* 禁止用 Mock 结果证明端到端完成；
* 依赖安装成功不等于实验通过。

## 5. 每阶段验收流程

```text
实现 → 单元测试 → 集成测试 → 安全测试 → 阶段验收
→ 独立只读审查 → 修复阻断问题 → 再次验收
→ 生成 RESULT → 生成 REVIEW → Commit → Tag → 询问用户
```

## 6. 测试命令约定

```bash
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/acceptance
uv run pytest tests/security
uv run pytest tests/cross-platform
```

阶段验收以 `reports/stages/Sx-REVIEW.md` 中记录的最终命令结果为准。

## 7. 质量门禁

* 测试未全部通过时不得询问进入下一阶段；
* 不得降低验收标准；
* 不得将阻断问题简单推迟；
* 必须继续修复或明确报告无法完成的技术原因；
* 独立审查没有阻断问题才算阶段完成。

## 8. 性能与可观测性

* 关键路径记录性能指标（编译、索引、校验、检索）；
* RESULT 报告记录性能数据；
* 评估结果记录成本（模型调用）；
* 失败必须有可诊断日志。
