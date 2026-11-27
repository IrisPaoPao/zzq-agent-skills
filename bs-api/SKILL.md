---
name: bs-api
description: 通过 bsq-api CLI 调用博思开放平台 / 行业应用 V2.0 加密接口，支持连接管理（含从 Api-Tool-Plus 导入）、接口清单与模板拉取、通用接口调用、电子凭证开具/查询/作废/下载及离线报文加解密，替代 Windows 版 Api-Tool-Plus.exe。适用于行业接口联调、开凭证与排查响应；不用于 OpenAPI Config Studio 全局配置包导出（使用 bs-openapi-config-studio）或数据库查询（使用 bs-database-query）。
---

# 博思开放平台 / 行业应用接口调试与开凭证

使用 `bsq-api`，全程通过 HTTP + V2.0（AES-128-ECB + PKCS7 + SHA-512）协议通信，不依赖 GUI 或浏览器。源 CLI 在 `bs-project-tools/bs-api-cli`，源 Skill 在 `zzq-agent-skills/bs-api`；不修改已安装副本。完整参数以 `bsq-api --help` 和子命令帮助为准；按任务查阅 [commands.md](references/commands.md)。

## 定位与连接

1. 先检查 `command -v bsq-api`。缺少命令时在已找到的 CLI 源目录运行 `pipx install -e /实际路径/bs-project-tools/bs-api-cli --force`，或在源目录通过当前 Python 运行 `python3 -m bs_api.cli`。
2. 用 `bsq-api config list -o table` 查看脱敏后的连接元数据；结合用户指定环境确认 `-p/--profile`。存在多个测试环境时不猜测默认连接，先只读核对。配置默认位于 `~/.config/bsq-api/config.json`（权限要求 `0600`），可用 `BS_API_CONFIG` 或 `--config` 切换。
3. 若用户提供了 `Api-Tool-Plus` 的 `api_config.json` 或工程 ZIP，可用 `bsq-api config import-tool <路径>` 导入（自动过滤无效调试项）。若用户手动配置新连接，优先使用 `--app-key-env` 或 `--app-key-stdin`；不在源码、命令参数、文档或会话输出中写入、打印明文 `app_key`。

## 标准调用流程

1. **只读探索**：先 `bsq-api -p <profile> types -o table` 核对分支（如 `VOUCHER`、`COMMON`、`ZHSF`），再 `bsq-api -p <profile> apis -b <branch> --search <关键字> -o table` 定位精确 `method`，最后用 `bsq-api -p <profile> template <method> -b <branch> --save-to <文件>` 拉取服务端标准入参模板。
2. **构造与预演**：按模板与业务需求构造 JSON 入参后，先追加 `--dry-run` 预演，核对目标 URL（`{url}/api/{branch.lower()}/{method}`）、分支、加密版本（目前仅支持 `2.0`）和业务字段。
3. **执行与核验**：
   - `bsq-api` 默认自动对响应中的嵌套 JSON / Base64 `message` 做二次解码；需看原始返回时追加 `--raw-message`，排查签名或网关异常时追加 `--show-envelope`。
   - 业务接口响应 HTTP 200 且验签解密成功但 `result != "S0000"` 时，命令仍会向标准输出打印完整解包 JSON 并返回退出码 `2`；网络、签名或配置错误返回退出码 `1`。
   - 调用凭证下载接口（`downloadVoucherByCode`）优先使用 `--save-dir <目录>` 将 `voucherFile`（PDF）和 `voucherXml`（XML）自动解码落盘，避免大段 Base64 占满输出。

## 授权与副作用边界

- **可直接执行的只读/离线操作**：`config list`、`types`、`versions`、`apis`、`template`、`voucher query`、`voucher download`、`crypto encrypt/decrypt` 以及任意命令带 `--dry-run`。
- **必须先获得用户明确授权的有副作用操作**：`voucher issue`、`voucher writeoff` 以及通过 `call` 调用会产生业务单据、状态变更或数据写入的接口（如开具、作废、冲销、接收送货单等）。必须明确确认目标 `--profile`、`-b/--branch`、关键业务参数（如 `busNo`、`voucherCode`、`voucherBusType`）后才去掉 `--dry-run` 实际发送。
- 写接口遇超时、5xx 或网络中断后不盲目重复发送开具请求；先用 `voucher query --bus-no <流水号>` 核对实际开具结果，再决定后续操作。
