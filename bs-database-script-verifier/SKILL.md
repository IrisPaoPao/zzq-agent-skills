---
name: bs-database-script-verifier
description: 在 saas-database 仓库中通过工作区自带启动脚本（sh bin/start / start.bat）在固定验证库执行并验收 Flyway 迁移脚本。覆盖行业应用（MySQL 与 Oracle 双库）与运营支撑门户（仅 MySQL），执行前通过 usql（bs-database-query）只读核查目标库无待执行结果且可顺利执行不跳过，执行中直接在工作区切换 db.properties 并跑起自研 FlywayBoot，执行后核对迁移入账与对象变更并第一时间还原工作区配置文件。当用户提到"验证脚本执行""在验证库跑脚本""验证迁移脚本""验证 MySQL/Oracle 脚本执行""跑 FlywayBoot 验证"时触发。
---

# BS Database Script Verifier

## 定位与适用范围

与 `bs-database-script-generator`、`bs-database-script-organizer` 共同构成 `saas-database` 脚本的「生成 → 整理 → 验证执行」三段链路：

| 门类 | 仓库目录 | 必验验证库 | 说明 |
| --- | --- | --- | --- |
| 行业应用 | `行业应用/` | **MySQL + Oracle**（按 `<门类>/tool/config/sys-config.table` 中非空基准方言核对；若某方言未启用则仅验启用方言） | 两个方言分别核查、分别执行、分别验收 |
| 运营支撑门户 | `运营支撑门户/` | **仅 MySQL** | 门户通常不启用 Oracle；切勿误往 Oracle 库跑门户脚本 |

> 本 Skill 负责在固定验证库上**真实执行待验迁移脚本并验收结果**；数据库只读探查统一调用 `bs-database-query`（`usql`）。

## 三大验收铁律

1. **执行前 — 目标库尚无待执行语句的执行结果**
   - 根据待验脚本内容，用 `usql` 发方言原生只读 SQL 核对目标表、列、索引或记录现状。
   - 新增列/表/索引/数据时，必须确认目标对象或记录**尚不存在**；`MODIFY` / `UPDATE` / `DELETE` 类脚本，必须确认变更前后状态可明确区分。
   - 若待执行结果已存在于目标库，Groovy 幂等条件（`missColumn` / `missTable` / `missIndex` / `notExist`）会静默走 `else` 分支跳过执行，造成“假通过”；此时**立即停止并向用户报告**，严禁擅自删列、删表或删数据。
2. **执行前 — 目标库可执行不跳过**
   - 用方言原生 SQL 确认当前库 / schema 归属，避免连错库。
   - 查询目标产品对应的 `*_SCHEMA_VERSION` 表（Oracle 必须用**带双引号的小写列名**，如 `"version"`、`"success"`），确认：
     - 待验版本（点分全版本号，如 `3.0.8.7.990000.00.24`）**尚未入账**；
     - 目标产品下**无阻塞性的失败记录**（`success = 0`）；
     - 核对库内实际基线值，确定正确的 `baseLine`（通常为 `1`，**严禁猜成 `1.0`**）。
   - 由于直接在当前工作区执行（不建临时隔离目录），执行前若发现目标库当前版本落后于待验版本、存在额外未执行的中间脚本，先列出清单向用户确认再运行。
3. **执行后 — 目标库执行成功且工作区零残留**
   - 核对启动器退出码为 `0`，启动日志中的产品、版本和实际迁移数与本次预期一致（明确包含待验脚本，而不是 `0` migrations 或全跳过）。
   - 用 `usql` 只读回查 `*_SCHEMA_VERSION`（确认待验版本入账且 `success = 1`，且无新增 `success = 0` 失败记录）和目标对象结构/数据（含列类型、长度、默认值与注释；若整理产物本身丢失注释如 `COMMENT ''`，须在验收结果中如实标注）。
   - **无论执行成功、失败还是中途报错中断，第一时间还原工作区被修改的配置文件**，并执行 `git status` / `git diff` 确认工作区配置文件零残留。

## 验证库配置与执行策略

- **凭据只存 `usql`，路由映射内置在本 Skill**：
  - 真实连接串、账号与密码统一且只保存在本机 `usql` 私有配置文件中（macOS：`~/Library/Application Support/usql/config.yaml`，Linux：`~/.config/usql/config.yaml`，权限 `0600`）。
  - 门类/产品/方言到 `usql_alias` 的无密码路由映射直接维护在 [references/verify-db-config.md](references/verify-db-config.md)（按「产品级覆盖 → 门类默认」顺序匹配）。若命中的 `usql_alias` 尚未在本机 `usql` 配置中存在，立即停止并提示用户补充，**严禁猜库**。
  - **严禁**将真实密码、账号、主机或完整连接串写入仓库文件、日志或回复中。
- **不隔离目录，直接在工作区运行**：
  1. 定位启动目录与配置文件：
     - 行业应用：`行业应用/nontax-flyway-db/nontax-flyway-db-1.0.3/`（配置：`config/db.properties`）
     - 运营支撑门户：`运营支撑门户/nontax-flyway-db/nontax-flyway-db-1.0.3/`（配置：`config/db.properties`）
  2. 先将原 `<启动目录>/config/db.properties` 完整备份到仓库外临时路径（如 `mktemp` 文件）并绑定 `trap` 兜底。
  3. 在内存中从本机 `usql` 配置读取目标 `usql_alias` 的连接参数，转换为 `db.type` / `db.driverClassName` / `db.url` / `db.username` / `db.password` 写入工作区 `config/db.properties`（同时注释原生效数据源段，确保前后 `usql` 查库与 `bin/start` 跑脚本天然指向同一个库），并同步核对写入四项运行参数（若原文件缺 `baseLine` 则补齐）：
     ```properties
     busProduct=<目标产品目录名，如 04_complex_charge>
     version=<目标版本号，如 3.0.8.7>
     baseLine=<与目标库基线一致的整数或规范串，如 1>
     isCloseWindowOnSucc=true
     ```
  4. 进入 `<启动目录>`，检查启动脚本参数解析后执行：
     - macOS / Linux：`sh bin/start <version>`
     - Windows：`bin\start.bat <version>`
  5. 执行完毕（或发生异常时通过 `trap` / `try-finally` 兜底）**立即将备份的原配置文件还原覆盖回工作区**，删除仓库外临时备份文件，并用 `git diff` 核对 `config/db.properties` 已完全恢复且无无关日志残留。

## 标准工作流程

1. **识别待验范围与路由别名**
   - 确认门类（行业应用 / 运营支撑门户）、业务产品（`busProduct`）、目标版本（`version`）、待验脚本文件及点分版本号（如 `V3.0.8.7_990000_00_24__...` 对应表中 `3.0.8.7.990000.00.24`）。
   - 按 [references/verify-db-config.md](references/verify-db-config.md) 的路由映射表（先产品覆盖、再门类默认）确定目标方言对应的 `usql_alias`，并核对该别名存在于本机 `usql` 配置中。
   - 阅读待验方言脚本，列出需要执行的 DDL/DML 对象与预期变更（表名、列名、类型、长度、注释、索引或核心行）。
   - 行业应用若同时启用 `mysql` 与 `oracle`，依次对两个库完成以下第 2–5 步；运营支撑门户只验证 `mysql`。
2. **执行前只读核查（`bs-database-query` / `usql`）**
   - 使用 [references/sql-checks.md](references/sql-checks.md) 中的方言原生 SQL：
     1. 确认当前连接 schema 正确；
     2. 确认待验变更的结果在目标库**尚不存在**（满足铁律 1）；
     3. 确认 `*_SCHEMA_VERSION` 无该版本记录、无阻塞失败记录，并读取实际基线值（满足铁律 2）。
3. **备份配置并切换工作区到目标验证库**
   - 先备份原 `<启动目录>/config/db.properties` 到仓库外临时文件，再在内存中用该 `usql_alias` 的连接参数写入 `db.type` / `db.driverClassName` / `db.url` / `db.username` / `db.password`，并同步核对 `busProduct`、`version`、`baseLine`、`isCloseWindowOnSucc=true`。
   - **切库必检**：严禁只改 JDBC URL/账号密码却沿用原 `busProduct`（例如仍为 `01_standard`）。
4. **运行工作区启动脚本**
   - 在对应 `<启动目录>` 运行 `sh bin/start <version>`（或 `bin\start.bat <version>`），保留关键日志摘要（产品、版本、执行脚本名称、迁移条数、退出码）。
   - 执行结束立即还原工作区 `config/db.properties`，并确认 `git diff` 对配置文件无改动。
5. **执行后只读验收（`bs-database-query` / `usql`）**
   - 再次通过 `usql` 查询 `*_SCHEMA_VERSION` 与目标表结构/数据，确认版本号已入账（`success = 1`）、无新增失败记录、目标结构与业务数据均已按脚本预期生效。
   - 若多方言均完成且均已还原配置，汇总每个验证库的执行结果、迁移版本号、回查证据与遗留边界（例如未验重复执行、注释是否完整等）。

## 硬约束与避坑红线

1. **严禁对 `bin/start` / `start.bat` 传原生 Flyway 子命令**：仓库启动器封装了自研 `FlywayBoot`，单个命令行参数会被解释为**目标版本号**并直接进入迁移逻辑（例如执行 `bin/start info` 会把 `info` 当作版本并触发迁移）。调用前必须核对启动脚本参数解析方式，不要猜测子命令。
2. **严禁切库不切产品与版本**：每次切换数据库连接，必须同步核对并修改 `busProduct` 与 `version`，确保不会把其他产品或历史版本脚本跑进当前验证库。
3. **严禁猜测 `baseLine=1.0`**：自研 `FlywayBoot` 提取升级版本时会截断小数形式（如 `1.0` 截成 `1.`），导致版本比较解析末尾空段抛出 `NumberFormatException: For input string: ""`，且报错前已经进入清理失败记录的步骤。必须先从目标库实际基线和启动器规则核对后再填（常见为 `baseLine=1`）。
4. **严禁使用 JDBC 通用元数据接口做全库扫描**：
   - MySQL 全库列扫描容易超时；
   - 旧 Oracle JDBC 驱动不支持 `Connection.getSchema()`，会抛 `AbstractMethodError`；
   - Oracle 迁移历史表 `*_SCHEMA_VERSION` 的列名为小写，查询时必须按实际列名加双引号（如 `"version"`、`"success"`）。
   - 统一通过 `bs-database-query`（`usql`）发方言原生只读 SQL，元数据条件限定到具体 schema 与目标表。
5. **严禁遗留修改后的 `db.properties`**：任何路径退出（正常完成、启动报错、人为中断）都必须第一时间还原工作区配置文件并确认 `git diff` 干净，防止把验证库配置或凭据误带入提交。
