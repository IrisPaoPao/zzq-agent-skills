---
name: bs-environment-resolver
description: 核对 BS 服务实际运行环境与 Nacos、数据源、usql 或 K8s 的对应关系，排查连错环境、配置漂移和多候选映射。仅查询已知库时用 bs-database-query。
---

# 环境定位

先列明目标服务、用户指定环境、租户或业务表及本次需要定位的资源。仅检查相关链路，明确区分配置、正在运行的实例和已核实的数据归属。

1. 本地服务按 bs-project-run 定位聚合根目录、共享配置和私有覆盖。运行 `./javarun status <service> --env <env> --json`，比对运行 PID 的环境、预期环境、配置指纹和端口。进程未知或已停止时只能确认静态配置。不要为了定位自动启动服务。
2. 部署实例按 bs-k8s 核对显式 profile、namespace、Deployment、容器和镜像版本。只提取配置引用及必要的非敏感字段。K8s namespace 与 Nacos namespace 分开核对，不按同名推断。
3. 按服务实际 profile、配置导入顺序及运行时覆盖定位 Nacos namespace、group、dataId 和动态数据源路由键。多租户时结合服务路由代码与可信租户上下文。不能把默认数据源当成所有请求的数据源。
4. 涉及数据库时按 bs-database-query 核实用户指定连接，或在本机比对候选驱动、端点、库名与 schema。仅用只读查询确认当前库、目标表和项目归属。连接冲突时列出不含凭据的候选与缺失证据，暂停依赖该映射的操作。

输出每项的预期值、观测值、证据来源与差异。禁止打印配置正文、完整地址串、账号或密钥。环境匹配不代表业务请求成功。
