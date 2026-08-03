# 快速开始

本页用 10 分钟完成 AES Lab 1.0.0 的第一次 Audit。

## 前置条件

已完成 [安装](installation.md) 与 [首次运行](first-run.md)，Dashboard 可访问。

## 第一步：准备一个项目

在 Dashboard 创建新项目，或指定一个已有的 Agent 项目目录。也可以在终端
创建项目：

```text
aes project create <项目名称> --target <目录>
```

查看项目状态：

```text
aes project status
```

## 第二步：运行 Audit

对项目目录执行静态审计：

```text
aes audit <项目路径>
```

审计会：

* 建立项目基线；
* 按适用的标准规则逐条检查；
* 输出发现项、评分与追溯信息；
* 对无法确定的问题标记为 `REVIEW_REQUIRED`，不会伪装成确定性失败。

以 Markdown 或 JSON 格式导出报告：

```text
aes audit <项目路径> --format markdown
aes audit <项目路径> --format json
```

## 第三步：查看报告

报告在 Dashboard 的 Audit 页面可见，也可直接读取终端输出。每条发现项
包含：

* 规则编号与等级（MUST / SHOULD 等）；
* 命中位置；
* 对应知识来源与实验依据；
* 修复建议。

## 第四步：修复并复检

按报告修复项目后重新运行：

```text
aes audit <项目路径>
```

确认无阻断问题后，可通过
[项目迁移](../user-guide/project-migration.md) 分阶段应用改造。

## 下一步

* [项目审计指南](../user-guide/project-audit.md)
* [运行时评估](../user-guide/runtime-evaluation.md)
* [连接 Coding Agent](../user-guide/mcp-and-coding-agents.md)
