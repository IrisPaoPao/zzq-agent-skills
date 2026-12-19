## 历史和反馈

有工作区时，下列 runtime 命令创建并持久化 run：build、start、up、stop、restart、login、token、workspace init、workspace update、workspace smoke。status、doctor、history、feedback 只读或追加记录，不创建新 run。

查询：

```bash
bs-java-run history
bs-java-run history --limit 50 --service <service>
bs-java-run history --failed --json --workspace <directory>
bs-java-run history --run-id <uuid>
```

history 参数是 -n/--limit（默认 20）、--service、--failed、--run-id/--runId、--json 和 --workspace。普通模式逐行摘要；过滤错误和告警写 stderr。--json 的 stdout 是 store.list 完整对象 records、truncated、queryError、storageWarning。

feedback 的 runId 可用位置参数或 --run-id/--runId 指定，故障描述必须从 stdin 读取固定 JSON：

```bash
printf '%s\n' '{"phenomenon":"服务启动后退出","steps":["查看 status","检查本次启动日志"],"verification":"确认端口和日志","confidence":"confirmed"}' \
  | bs-java-run feedback --run-id <uuid> --json --workspace <directory>
```

输入只允许 phenomenon、steps、verification、confidence 四个字段；phenomenon/verification 每项最多 1000 字符，steps 为 1 到 20 项且每项最多 1000 字符，confidence 只能是 confirmed 或 suspected，整个输入不超过 64 KiB。凭据样式文本会脱敏。成功 JSON 含 runId、saved、storageWarning；普通模式成功输出一行，错误写 stderr。

历史记录默认保留 30 天、总量不超过 20 MiB、单记录不超过 256 KiB，目录 0700、文件 0600。记录不保存原始命令行、密码、Token、Cookie、实例 UUID 或完整 JVM 参数。历史查询先定位 runId 和失败阶段，再检查对应日志和 status JSON，最后用 feedback 记录可复现现象、步骤和验证；历史只是线索，不能替代当前现场。
