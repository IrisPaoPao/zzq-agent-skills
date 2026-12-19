---
name: bs-log-diagnosis
description: 联合 BS Java 服务日志、请求链路、部署版本和 Git 历史定位线上或本地故障根因。单纯查询 Pod 或查看本机进程使用对应工具。
---

# 跨服务故障定位

1. 锁定环境、服务、发生时间与时区、业务键或 TID。优先沿用用户提供的报错和脱敏附件。核实部署版本与候选代码版本，保留不确定项。
2. 本地按 bs-project-run 查目标运行记录和日志。集群按 bs-k8s 选择 profile、namespace、Pod、容器并运行 `bsq-k8s -p <profile> -n <namespace> logs <pod> -c <container> --tail 100 --since 600 --timestamps`，容器重启时检查上一实例。仅在用户明确指定 Grafana 时按 bs-grafana 查已核实的 Loki 标签和带时区的时间窗。
3. 按关联 ID 追踪入口、首次异常、下游响应和重试。没有关联 ID 时交叉核对业务键、时间、线程与实例，标明关联置信度。限制窗口和行数，先脱敏再展示。把后续包装异常与最早可解释的错误分开。
4. 在已确认版本运行 `git show <commit>:<path>`、`git blame -L <start>,<end> <commit> -- <path>` 和 `git log -S '<symbol>' <commit> -- <path>`。验证异常分支的入参、配置及数据条件。需查库时经 bs-database-query 只读核对。
5. 给出最短证据链、可排除的原因、仍需验证的假设和最小复现方法。仅排障时不重启、不改代码、不执行修复 SQL。
