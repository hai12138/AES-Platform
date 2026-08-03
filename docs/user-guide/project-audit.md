# 项目审计（Project Audit）

审计是 AES Lab 1.0.0 的核心能力：对项目建立基线，按适用的标准规则逐条
检查，并输出可追溯的差距报告。

## 运行审计

```text
aes audit <项目路径>
```

首次审计会自动建立项目基线（Project Baseline）。之后再次审计会与基线
对比，识别新增、已修复与仍然存在的问题。

## 输出格式

```text
aes audit <项目路径> --format terminal
aes audit <项目路径> --format json
aes audit <项目路径> --format markdown
aes audit <项目路径> --format html
aes audit <项目路径> --format sarif
```

## 报告内容

每条发现项包含：

* 规则编号（AES-100 ~ AES-1400 领域）与等级（MUST / SHOULD 等）；
* 命中文件与位置；
* 规则来源：标准规则 → 知识原子 → 书籍原文 → 实验结果的完整追溯链；
* 修复建议。

## REVIEW_REQUIRED

当校验器无法确定某条结论是否成立时，会返回 `REVIEW_REQUIRED`，而不是
伪造确定性的通过或失败。此类问题需要人工复核：

* 在报告中定位 `REVIEW_REQUIRED` 条目；
* 补充证据（原文、实验、规则）后重新审计。

## 审计报告管理

查看历史审计：

```text
aes audit inspect <audit-id>
```

对比两次审计：

```text
aes audit compare <旧审计-id> <新审计-id>
```

## 与 Validate 的关系

`aes validate <项目路径>` 是轻量校验入口，适合快速检查；`aes audit` 提供
完整报告与基线对比。两者共用同一套规则解析与校验引擎。

## 相关文档

* [快速开始](../getting-started/quick-start.md)
* [运行时评估](runtime-evaluation.md)
* [项目迁移](project-migration.md)
