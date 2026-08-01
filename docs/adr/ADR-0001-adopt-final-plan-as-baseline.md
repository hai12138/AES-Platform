# ADR-0001：采纳最终开发方案为最高基线

状态：ACCEPTED  
日期：2026-08-01  
关联文档：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`

## 背景

AES Lab 进入 S0 阶段。仓库初始无已接受 ADR，无设计基线冲突。
为避免后续阶段对产品范围与架构产生分叉解释，需要固化唯一最高基线。

## 决策

1. 采纳 `docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 为 S0—S13 全部阶段的最高设计基线；
2. 文档优先级：已接受 ADR > 最终开发方案 > SYSTEM-ARCHITECTURE.md > DOMAIN-MODEL.md >
   MILESTONES.md > AGENTS.md > 当前阶段 PLAN > 代码与测试既有契约；
3. 任何对最终方案的缩减、重定义或降级必须由用户明确同意并以 ADR 记录；
4. 文档冲突按上述优先级消解；无法消解时停止相关实现并报告。

## 理由

* 消除多 Agent、多阶段实施中的解释分歧；
* 保证“不开发 MVP、阶段代码直接进入最终产品”可被机器与人工双重校验；
* 为公共 Schema、模块依赖方向与处理链路提供冻结依据。

## 影响

* 后续阶段不得自行改变产品范围；
* S0 交付物必须与基线逐条对应；
* 契约变更需要 ADR 与用户同意。

## 替代方案

* 允许各阶段自解释：被否决，会产生无法收敛的架构漂移。
