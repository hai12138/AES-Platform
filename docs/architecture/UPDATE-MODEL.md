# AES Lab 更新模型（UPDATE MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.7、14、15（S13）节  
对应契约：`update-bundle.schema.yaml`、`compatibility-manifest.schema.yaml`、`project-lock.schema.yaml`、`migration-plan.schema.yaml`

## 1. 两类更新

* 知识更新：`ai-agent-book` 上游新 Commit（第 2 节）；
* 平台更新：AES Lab 自身版本升级（第 3 节）。

两者互不干扰：知识更新不自动改动稳定规范；平台更新不静默改动项目配置。

## 2. 上游知识更新

```text
获取新 Commit
→ 创建新快照
→ 文件 Diff
→ AST Block Diff
→ Knowledge Diff
→ Experiment Diff
→ Impact Analysis
→ 更新派生索引
→ 运行回归测试
→ 等待人工批准
```

自动允许：

* 新建原始快照；
* 更新全文与向量索引；
* 生成候选知识差异；
* 生成影响报告。

自动禁止：

* 修改稳定规范；
* 修改 MUST 等级；
* 修改 Skill 正式工作流；
* 修改 Validator 发布门禁；
* 改变已有项目锁定版本。

## 3. 平台更新

### 3.1 Update Bundle

```yaml
bundle_id:
version:
kind: FULL | INCREMENTAL | SECURITY
platform: windows | linux | macOS | all
requires_aes_version:
contents:            # 文件路径 + 哈希 + 大小
schema_migrations:   # 数据库迁移计划
compatibility:       # 最低/最高兼容
changelog:
signature: {algorithm, value, public_key_ref}
created_at:
```

### 3.2 流程

```text
aes update check   → 检查可用更新与兼容性
aes update apply   → 校验签名 → 备份 → 应用 → 迁移 → 验证
aes update rollback→ 恢复备份 → 回滚迁移 → 验证
```

更新前自动备份；失败自动回滚；回滚不修改项目锁定。

### 3.3 离线 Bundle

支持无网络安装与更新；离线包同样签名与校验。

## 4. 版本锁定（Project Lock）

```yaml
lock_id:
project_root:
aes_version:
locked_at:
standards_version:      # 规范集版本/哈希
rules_version:
profiles:
source_snapshot_pins:   # source_id → commit_sha
skills_version:
workflows_version:
updater_policy: {mode: auto|manual, allowed_scopes: [...]}
content_hash:
```

规则：

* 项目锁定版本是升级/校验的基准；
* 知识上游更新不得改变已有项目锁定版本；
* 平台升级前检查兼容性（compatibility manifest）；
* `aes project upgrade` 在用户批准后更新锁定。

## 5. 兼容性清单

`compatibility-manifest.schema.yaml` 记录 AES 版本对平台、Python、开发工具、MCP 传输、
模型 Provider、存储后端的支持状态（SUPPORTED / UNSUPPORTED / UNTESTED），
作为更新前检查与回滚判断依据。

## 6. 回滚

回滚覆盖：

* 平台代码（恢复备份）；
* 数据库（迁移回滚）；
* 项目配置（不静默覆盖，恢复用户配置备份）；
* 项目锁定（保持或显式恢复）。

回滚后必须运行验证，确认恢复可用状态。

## 7. 验收要点（S13）

* 全新机器安装；
* 离线安装；
* 更新；
* 回滚；
* 卸载；
* 三平台测试；
* 真实项目端到端测试；
* `ai-agent-book` 新快照升级演练。
