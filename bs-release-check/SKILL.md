---
name: bs-release-check
description: 只读核对 BS 发布前置条件、版本分支、数据库脚本、Jenkins 构建和 Jira 交付范围。实际 tax 封板发布另按 bs-tax-bugfix-release。
---

# 发布前检查

以用户指定发布线、目标版本、服务清单、任务号为准。缺少基线时先从已有发布记录、仓库和分支关系查找，不推断发布范围。

- 逐仓运行 `git status -sb`、`git rev-parse HEAD` 和 `git branch -vv`，用 `git ls-remote` 核实目标分支或标签。核对本地已有对象的 `git log <base>..<head>` 与 `git diff --name-status <base> <head>`。远端对象不可用时注明未比较的提交。对齐 POM、父版本、内部依赖、发布标签和实际构建参数。
- 按 bsq-jira-query 读取任务和备注，比对需求、改动与验证范围，列出未关联或未包含的提交。未使用 Jira 的项目省略此项。
- 根据实际变更核对数据库仓库及版本、双库方言、脚本次序、配置项、外部接口和回退依赖。按 bs-database-script-verifier 审核脚本，区分静态审核、已合入、已执行及已核对数据。
- 按 bs-jenkins-cli 执行 `bsq-jenkins -s <server> status <job>`。核实具体构建号、分支和提交。最新成功构建缺少目标提交证据时不能认定已覆盖。需要部署证据时另核实镜像和运行实例。E2E 依据实际业务验证记录判断。

按服务列出目标、观测证据、阻塞项和未覆盖项。仅做检查，不触发构建、合并、打标签、提交、发布或更新 Jira。
