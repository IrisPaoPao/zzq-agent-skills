---
name: bs-grafana
description: 仅在用户显式调用 bs-grafana 排查数电票项目的现场问题时使用。通过 Grafana HTTP API 按执行时间、traceId 或报错线索查询微服务日志，必要时从已确认的 MySQL 数据源核对单位名称。
---

# Grafana 日志与单位查询

仅当用户在聊天中通过技能选择器艾特本技能，或使用 `$bs-grafana` 显式调用，并且任务属于数电票项目现场问题排查时，才执行本技能。显式调用即为本次使用的确认。

使用 `bsq-grafana`，源代码位于 `bs-project-tools/bs-grafana-cli`。命令未安装时，从找到的源码目录执行 `pipx install -e <源码目录>`。先用 `bsq-grafana config list` 核对连接。当前已验证的 `leqi` 配置指向 `https://med.chinaebill.cn/grafana`（Grafana 9.5.8），日志源为 `Loki`，`tax_base_agency` 对应 MySQL 数据源「乐享云」，配置库为 `lexiangyun`。其他实例或环境先核对映射。配置字段以 `bsq-grafana config add --help` 为准。

直接运行 `bsq-grafana --profile <配置名> …`。CLI 会使用已注入的 `GRAFANA_TOKEN`，否则在 macOS 读取和该配置、实例地址绑定的钥匙串凭据并自动登录。首次配置钥匙串时，在终端用 `bsq-grafana --profile <配置名> --user <账号> auth setup` 无回显地输入密码。只有 CLI 明确报认证缺失时才需要补配置。一次性登录还可以显式使用 `--user` 和由私有管道供给的 `--password-stdin`。凭据不进命令参数、明文配置或查询输出。已知 Loki UID 时可用 `--loki-uid` 直接查询，避免依赖组织级数据源列表权限。

## 日志排查

- **有附件**：把附件当作证据，从出站调用行提取调用时间、操作名、目标路径和 TID。先核对时区与实际下游服务标签，再用同一 TID 和窄时间窗口查下游。已验证的映射为 `third-rpa` → `app=tax-thirdparty-rpa-server`。优先摘录下游原始异常和业务错误码。
- **只有功能或报错描述**：用 Loki 标签值核对环境和服务名，避免把 `collect` 简称直接当作标签值。没有时间范围时先看最近 30 分钟，并说明实际范围。先用已知错误原文缩小搜索，再参考项目代码中的接口、日志关键词或异常类。找到请求后用同一 TID 查询上下文及实际调用的下游。
- TID 缺失或未传递时，结合时间、操作名、接口和请求号寻找候选，说明关联依据和置信度。返回命中数、时间范围、服务和脱敏异常；达到结果上限时缩小窗口。仅传必要的查询条件，不上传整个附件或包含验证码、密码、Token 的原始报文。

```bash
bsq-grafana --profile leqi logs --service collect --since 30m --contains '<报错片段>'
bsq-grafana --profile leqi logs --service third-rpa --contains '<TID>' --start '<RFC3339>' --end '<RFC3339>'
```

## 按名称查单位

排查数电票项目的现场问题时，用户直接给出单位名称片段即可查询。`agencies` 只查询已确认数据源的 `tax_base_agency.agency_name`，按字面包含名称片段匹配。返回数据源、库名及所有读到的名称。需要其他表、字段或环境时，使用 `bs-database-query` 核对业务库与表归属。

```bash
bsq-grafana --profile leqi agencies --name 旺旺
```

用实际业务查询验证 Grafana 查询能力。该站点曾对 `SELECT DATABASE()` 和元数据查询返回 WAF `403`，但目标单位名称查询已通过页面与 API 验证。遇到 `403` 按实际响应报告，区分鉴权、网关、数据源错误和成功返回零条。查库只返回业务所需列，日志排查中发现单位时可用同一入口核对名称。
