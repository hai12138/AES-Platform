# 示例体验流程（Example Workflow）

本页提供一条完整的用户体验路径：从启动 AES Lab 1.0.0-rc.4 到查看最终报告。
示例任务固定为：

```text
修改示例项目中的 HTTP 客户端，
为 httpx 请求设置明确的连接超时和读取超时，
补充对应单元测试，并输出变更说明。
```

普通用户全程在界面完成，不需要使用命令行。CLI 是高级用户的入口（见文末）。

## 体验路径总览

```text
启动 AES Lab
→ 首次引导（5 步）
→ 导入体验项目
→ 配置执行配置（Host + Provider）
→ 新建任务（目标见 TASK.md）
→ 生成计划 → 批准计划
→ 启动任务：Agent 修改代码 → 运行测试 → 生成 Review
→ 查看 Diff / 测试结果 / Review → 批准或拒绝
→ 查看最终报告
```

## 0. 角色说明

* **Agent Host** 是实际执行者：阅读任务，在体验项目内修改代码、添加测试；
* **Model Provider** 提供模型推理；
* **AES Lab** 负责任务编排：计划、约束（允许/禁止修改文件）、事件、Diff、
  测试、Review 与报告。Agent 与 Provider 均可替换（Hosts / Providers /
  执行配置页动态读取注册中心，不绑定任何品牌）。

## 1. 启动 AES Lab

双击 **AES Lab**（安装版快捷方式）或便携目录下的 `aes-lab-launcher.exe`，
浏览器自动打开 http://127.0.0.1:8766。完成 Session Bootstrap 与 Setup 后
进入**首次引导**页面（详见 [FIRST-RUN.md](FIRST-RUN.md)）。

## 2. 导入体验项目

在首次引导第 4 步点「**创建体验项目**」，AES 会自动生成并导入示例项目
（无需源码仓库）。也可以手动导入：项目页 → 导入项目 → 创建体验项目，或粘贴
本地项目路径。

## 3. 配置 Agent 与 Provider（执行配置）

1. **Hosts 页**：点「检测」确认可用 Host；
2. **Providers 页**：选择 Profile（如 Xiaomi MiMo 或自定义 OpenAI-Compatible），
   填入 Base URL、模型 ID 与 API Key，点「测试连接」；
3. **执行配置页**：创建 `Host + Provider + 模型` 组合，设置模型请求预算。

先用 **Deterministic（离线）Provider + Generic Command Host** 即可走通全流程，
之后再换真实 Agent + 真实模型。Provider 的配置细节见
[MODEL-PROVIDER-ADAPTER-DEVELOPMENT.md](MODEL-PROVIDER-ADAPTER-DEVELOPMENT.md)。

## 4. 查看示例任务

体验项目内的 `TASK.md` 说明任务：允许修改
`src/aes_demo/client.py`、`tests/test_client.py`，禁止修改其它文件。

## 5. 新建任务并批准计划

1. **任务页** → 新建任务：选择体验项目，填写目标
   （“为 httpx 请求设置显式连接超时与读取超时，补充单元测试并输出变更说明”），
   选择执行配置；
2. 点「**生成计划**」：AES 生成计划（文件边界、测试命令、预算、回滚策略）；
3. 点「**批准计划**」：未批准前禁止执行。

## 6. 启动任务

点「**启动任务**」：Agent Host 在隔离工作区执行，AES 实时记录标准化事件
（HOST / MODEL / POLICY / TEST / DIFF / REVIEW），并监控文件范围与模型请求
预算——越界或超预算立即终止。

## 7. 查看 Diff / 测试 / Review

任务完成后，任务详情页显示：

* **Changed Files**：变更文件清单（预期只有两个允许修改的文件）；
* **Diff**：代码差异；
* **Tests Passed**：pytest 结果；
* **Review Result**：AES 审查结论（only_allowed_files / tests_passed /
  no_secret_leak / explicit_timeout），可**批准**或**拒绝**结果。

## 8. 查看最终报告

任务详情 →「查看报告」，导出 JSON / Markdown 报告（含计划、事件、Diff、
测试、审查、决策）。

## 9. 预期结果与成功判断标准

* Diff 只涉及 `src/aes_demo/client.py` 与 `tests/test_client.py`；
* 测试通过（pytest exit 0）；
* Review 结论为通过；
* 无 Commit / Push / Secret 泄露 / 全局配置污染。

## 高级：命令行入口（可选）

CLI 是高级用户入口，普通用户不需要：

```text
aes ui start              # 启动
aes ui stop               # 停止
aes setup run             # 初始化工作区
aes setup status          # 查看初始化状态
```

## 失败时如何恢复示例项目

* 重新创建：首次引导 → 创建体验项目（会重新生成）;
* 独立副本损坏：删除体验项目记录后重新创建；
* 任务执行失败：查看任务详情中的失败原因（Host 不可用 / Provider 鉴权 /
  预算不足 / 文件越界），按提示修复后新建任务重试；
* 测试失败：查看 `pytest` 输出，确认是否为预期行为差异，修复后重跑；不要为
  了通过测试而删除测试。

## 相关文档

* [快速开始（中文）](QUICKSTART.zh-CN.md)
* [首次运行](FIRST-RUN.md)
* [执行配置](EXECUTION-PROFILES.md)
* [Agent Host Adapter 开发指南](AGENT-HOST-ADAPTER-DEVELOPMENT.md)
* [Model Provider Adapter 开发指南](MODEL-PROVIDER-ADAPTER-DEVELOPMENT.md)
* [Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [故障排查](TROUBLESHOOTING.md)
* [示例项目 README](../examples/aes-demo-project/README.md)
