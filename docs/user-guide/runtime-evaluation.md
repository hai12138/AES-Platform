# 运行时评估（Runtime Evaluation）

AES Lab 1.0.0 的运行时评估在隔离环境中执行 Agent 用例，并与确定性评分器、
语义审查结合，产出可复现的评估结果。

## 概念

* Evaluation Dataset：用例集合（YAML 定义，包含输入、期望输出、评分器与
  门禁）；
* Runtime Adapter：执行方式（Fixture / Command / HTTP）；
* Approval：运行评估需要先获得批准；
* Semantic Review：对评估会话的语义质量进行审查。

## 准备数据集

数据集可以是项目内 YAML 文件，也可以是已注册的数据集：

```text
aes evaluate dataset list
```

## 申请批准

```text
aes evaluate approve --reason "本地确定性评估"
```

记录返回的批准 ID。

## 运行评估

```text
aes evaluate run <项目路径> --dataset <数据集> --approval <批准-id> --adapter fixture
```

查看状态与详情：

```text
aes evaluate status <evaluation-run-id>
aes evaluate inspect <evaluation-run-id>
aes evaluate trace <case-run-id>
```

## 语义审查

```text
aes semantic-review run <evaluation-run-id>
aes semantic-review inspect <review-id>
```

## 报告

```text
aes evaluate report <evaluation-run-id> --format terminal
aes evaluate report <evaluation-run-id> --format markdown
aes evaluate report <evaluation-run-id> --format json
```

对比两次评估：

```text
aes evaluate compare <旧-run-id> <新-run-id>
```

## 组合审计报告

将静态审计与运行时评估合并为一份 Assurance 报告：

```text
aes assurance <audit-id> <evaluation-run-id>
```

## 相关文档

* [项目审计](project-audit.md)
* [项目迁移](project-migration.md)
