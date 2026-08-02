# aes-cli

AES Lab 本地 CLI。

## 当前可用命令（随阶段交付）

* S3：`aes book compile/inspect/inspect-block/validate/diff/status`
* S4：`aes knowledge build/status/inspect/list/review/accept/reject/trace`
* S4：`aes evidence node/neighbors/path/validate`

冻结命令面（`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 10 节）不更名；
尚未实现的命令随后续阶段交付。

本地运行：Typer CLI，暴露完整 `aes` 命令面（S8 起逐步实现，S13 完整）。
