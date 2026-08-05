# 执行配置（Execution Profiles）（S13 E3）

执行配置组合 Host、Provider 与模型策略，任务执行时按执行配置选择运行方式。

## 概念

```yaml
execution_profile:
  name: Claude Code + Xiaomi MiMo
  host_type: claude-code
  provider_type: openai-compatible
  provider_profile: xiaomi-mimo
  model: <用户选择>
  provider_control_mode: AES_MANAGED
  max_model_requests: 20
  allow_paid_overage: false
```

## Provider 控制模式

根据 Host Capability 决定：

| 模式 | 含义 |
| --- | --- |
| `AES_MANAGED` | AES 解析 Provider 配置并注入 Host |
| `HOST_MANAGED` | Host 自行管理 Provider，AES 不注入 |
| `HOST_FIXED` | Host 固定协议，不允许切换 Provider |
| `UNSUPPORTED` | Host 不支持外部 Provider |

UI 根据 Host Capability 决定是否展示 Provider 选择。不得假设所有 Host 都能
自由选择任意模型。

## 策略

执行配置携带通用 Policy（`aes_api/e3/policy.py`）：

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

## 默认

```yaml
max_model_requests: 20
allow_paid_overage: false
```

## API

```text
GET  /api/v1/e3/execution-profiles
POST /api/v1/e3/execution-profiles
```

任务创建时选择执行配置；生成计划与启动任务时传入 `execution_profile_id`。
