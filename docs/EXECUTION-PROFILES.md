# 执行配置（Execution Profiles）

执行配置（Execution Profile）是 AES Lab 中“**哪个 Agent Host（执行器） +
哪个 Model Provider（模型服务） + 什么预算**”的组合，一个执行配置就是一份
可复用的运行方案。任务执行时按执行配置选择运行方式。

## 概念

```yaml
execution_profile:
  name: <执行配置名称，例如「通用命令 + OpenAI 兼容」>
  host_type: <Host 类型，例如 fixture / command / claude-code>
  provider_type: <Provider 类型，例如 deterministic / openai-compatible>
  provider_profile: <服务商资料，例如 xiaomi-mimo 或自定义>
  model: <模型 ID，由用户在可用模型中选择>
  provider_control_mode: AES_MANAGED
  max_model_requests: 20
  allow_paid_overage: false
```

## 三个角色

* **Agent Host（执行器）**：谁在执行任务（读取任务、修改代码、运行命令）；
* **Model Provider（模型服务）**：哪个模型服务在执行推理；
* **预算（Budget）**：一次任务最多允许多少模型请求、是否允许超额付费。

三者组合成一份执行配置。Agent Host 与 Model Provider 都来自注册中心
（适配器注册表），因此执行配置天然不绑定任何品牌——Claude Code、Xiaomi
MiMo 等只是示例 Host / Provider Profile。

## Provider 控制模式

根据 Host 的能力（Capability）决定：

| 模式 | 含义 |
| --- | --- |
| `AES_MANAGED` | AES 解析 Provider 配置并注入 Host |
| `HOST_MANAGED` | Host 自行管理 Provider，AES 不注入 |
| `HOST_FIXED` | Host 固定协议，不允许切换 Provider |
| `UNSUPPORTED` | Host 不支持外部 Provider |

UI 根据 Host Capability 决定是否展示 Provider 选择。不得假设所有 Host 都能
自由选择任意模型。

## 预算

每个执行配置携带任务预算：

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `max_model_requests` | 20 | 一次任务最多允许发起的模型请求次数 |
| `allow_paid_overage` | false（否） | 达到请求上限后是否允许继续产生费用 |

超出 `max_model_requests` 后任务会被终止；`allow_paid_overage` 默认关闭，
严格控制成本。

## 安全策略

执行配置携带通用 Policy：

```yaml
working_directory:
allowed_files:
forbidden_files:
allowed_commands:
forbidden_commands:
allow_git_commit: false
allow_git_push: false
allow_global_config_change: false
allow_network:
model_request_budget: 20
paid_overage: false
```

即使 Host 不支持文件白名单，AES 也通过执行前哈希 + 文件系统监控 + Git Diff +
执行后验证实现补偿控制。

## 如何在界面创建执行配置

1. 打开 **执行配置页**（`/execution-profiles`）；
2. 新建执行配置：选择 **Agent Host（执行器）**；
3. 若该 Host 支持 Provider 选择，再选择 **Model Provider（模型服务）**、
   **服务商资料（Profile）** 与模型；
4. 设置预算（`max_model_requests`、`allow_paid_overage`）；
5. 保存后在 **任务页** 新建任务时选择该执行配置。

也可以在 **配置中心（设置页 `/settings`）** 查看/调整预算与安全项。

## 推荐预设

配置中心提供三组推荐预设：

* **离线安全预设**：Fixture Host + 确定性 Provider，不访问网络、不产生费用；
* **通用命令预设**：Generic Command Host + OpenAI 兼容 Provider，适合接入
  常见模型服务；
* **严格预算预设**：模型请求上限 20、禁止超额付费、禁止 git push。

## 示例 Provider Profile

Xiaomi MiMo 是一个预置的 Provider Profile（openai-compatible 适配器），
Claude Code 是一个预置的 Agent Host 适配器，二者只是**兼容性示例**，不是
平台的默认方案。同机制可接入任意 OpenAI 兼容服务。接入步骤见
[CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md)。

## API

```text
GET  /api/v1/e3/execution-profiles
POST /api/v1/e3/execution-profiles
```

任务创建时选择执行配置；生成计划与启动任务时传入 `execution_profile_id`。
