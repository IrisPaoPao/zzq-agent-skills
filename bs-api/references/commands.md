# 按任务查阅 bsq-api 命令

以下 `demo` 均为占位连接名，实际执行前先用 `bsq-api config list -o table` 确认目标 `-p/--profile` 与分支。有副作用的写操作先用 `--dry-run` 核对，经用户明确授权后再实际发送。

## 连接配置与导入

```bash
# 查看脱敏后的连接清单
bsq-api config list -o table

# 新增连接（推荐通过环境变量引用 app_key）
bsq-api config add demo \
  --url http://api.example.internal/industry-demo \
  --app-id DEMO_APP_001 \
  --app-key-env BS_API_DEMO_KEY \
  --branch VOUCHER \
  --default

# 从 Api-Tool-Plus 的 api_config.json 或工程 ZIP 导入（默认自动过滤无效项）
bsq-api config import-tool /path/to/api_config.json --default-first

# 切换或删除连接
bsq-api config use demo
bsq-api config remove demo
```

## 接口发现与标准模板

```bash
# 查可用分支/类型与加密版本
bsq-api -p demo types -o table
bsq-api -p demo versions

# 列出接口并按关键字筛选
bsq-api -p demo apis -b VOUCHER --search Voucher -o table

# 拉取并保存指定接口的标准入参模板
bsq-api -p demo template invoiceBusVoucher -b VOUCHER --save-to /tmp/issue.json
```

## 通用接口调用与离线加解密

```bash
# 预演构造 V2.0 加密请求信封（不发网络请求）
bsq-api -p demo call invoiceBusVoucher -b VOUCHER -f /tmp/issue.json --dry-run

# 实际调用（默认自动解码内层 Base64 message）
bsq-api -p demo call invoiceBusVoucher -b VOUCHER -f /tmp/issue.json

# 查看外层加解密信封 / 保留原始 message
bsq-api -p demo call queryVoucherByBusNo -b VOUCHER -d '{"busNo":"BN001"}' --show-envelope --raw-message

# 离线加解密调试
bsq-api -p demo crypto encrypt -d '{"busNo":"BN001"}'
bsq-api -p demo crypto decrypt -f /tmp/resp_envelope.json
```

## 电子凭证快捷命令（规范 V1.0.5）

`voucher` 子命令默认优先使用连接配置中的 `default_branch`，未设置时回退为 `VOUCHER`；也可通过 `-b` 显式覆盖。

```bash
# 1. 凭证开具（--file-pdf / --attach-zip 自动转 Base64）
bsq-api -p demo voucher issue -f /tmp/issue.json --dry-run
bsq-api -p demo voucher issue -f /tmp/issue.json --bus-no BN20261127001

# 2. 凭证查询（只读）
bsq-api -p demo voucher query --bus-no BN20261127001
bsq-api -p demo voucher query --voucher-code VCH0001

# 3. 凭证作废
bsq-api -p demo voucher writeoff --voucher-code VCH0001 --operator 张三 --reason 开具信息有误 --dry-run
bsq-api -p demo voucher writeoff --voucher-code VCH0001 --operator 张三 --reason 开具信息有误

# 4. 凭证下载（自动解码 PDF/XML 并落盘，不刷屏 Base64）
bsq-api -p demo voucher download --voucher-code VCH0001 --save-dir ./downloads
```

### 电子凭证 V1.0.5 标准服务标识速查

| 功能 | `method` | 必填核心入参 | 响应 `message`（Base64 解码后） |
|---|---|---|---|
| 凭证开具 | `invoiceBusVoucher` | `busNo`, `busDateTime`, `voucherBusType`, `voucherParams` | `voucherCode`, `voucherId`, `createTime`, `pictureUrl` |
| 按流水号查询 | `queryVoucherByBusNo` | `busNo` | `voucherBusType`, `busNo`, `voucherCode`, `voucherId`, `pictureUrl`, `invoiceDate` |
| 按凭证编号查询 | `queryVoucherByCode` | `voucherCode` | `voucherBusType`, `busNo`, `voucherCode`, `voucherId`, `pictureUrl`, `invoiceDate` |
| 凭证作废 | `writeOffVoucherByCode` | `voucherCode`, `operator`, `reason` | 响应说明文本或空 |
| 凭证下载 | `downloadVoucherByCode` | `voucherCode` | `voucherFile`（PDF Base64）、`voucherXml`（XML Base64） |
