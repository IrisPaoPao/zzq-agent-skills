---
name: bs-database-script-organizer
description: 在 saas-database 仓库中整理与归档 Flyway 数据库迁移脚本（复刻 数据库脚本工具.exe）。自动扫描 temp 目录下的待交付脚本，调用官方 SQL 翻译引擎极速批处理校验语法与分表规则，生成多方言版本（TDSQL、MySQL、DRDS、Oracle、DM、Kingbase 等），编排 Flyway 递增版本序号，更新 schema_version.sql 与分表配置，并将源脚本安全归档至 backup/ 目录。支持 --dry-run 预检、--undo 一键撤销还原与多业务防误触拦截。当用户在 saas-database 仓库提到"整理脚本""归档数据库脚本""跑脚本工具""脚本入库""分配版本号""撤销归档"时自动调用。
---

# BS Database Script Organizer

## 用途

在 `saas-database` 仓库中将开发人员放置在 `temp/` 目录下的草稿脚本整理为正式交付的 Flyway 迁移脚本，并归档源文件。
本工具完整复刻了 Windows 下的 `行业应用/tool/数据库脚本工具.exe` 与 `运营支撑门户/tool/数据库脚本工具.exe`，原生支持 macOS / Linux / Windows，且支持全局 CLI `bsq-sql-organize` 与 `--undo` 校验后撤销回退。

## 安装方式

### 方式 1：通过 Git 远程直接安装（推荐）
```bash
pipx install git+https://github.com/IrisPaoPao/zzq-agent-skills.git#subdirectory=bs-database-script-organizer --force
# 或使用 pip：
# pip install git+https://github.com/IrisPaoPao/zzq-agent-skills.git#subdirectory=bs-database-script-organizer
```

### 方式 2：本地仓库安装
进入技能目录执行：
```bash
./install.sh
```

安装完成后，在终端任意路径下均可直接运行全局命令 `bsq-sql-organize`（或使用本地入口 `./bin/bs-sql-organize`）。

## 快速运行命令

```bash
# 1. 针对指定业务和版本进行预检预览（强烈推荐，输出计划与分表 Diff，不改动任何文件）
bsq-sql-organize --platform <industry|operate> --business <business-directory> --version <program-version> --dry-run --verbose

# 2. 确认无误后执行正式整理与归档
bsq-sql-organize --platform <industry|operate> --business <business-directory> --version <program-version>

# 3. 发现整理内容有误时：一键撤销并还原源脚本（后悔药）
bsq-sql-organize --undo
```

### CLI 参数说明

| 参数 | 说明 | 示例 | 默认值 |
|---|---|---|---|
| `--undo` | **一键撤销**上次归档：校验归档后内容未变，再恢复源稿和配置、删除未修改生成物 | `bsq-sql-organize --undo` | - |
| `--platform` | 目标运行侧平台：`industry`（行业应用）、`operate`（运营支撑门户）或 `all` | `--platform industry` | `all` |
| `--business` | 业务目录名称（`temp/` 下的子目录） | `--business 13_certificate` | 全部业务（有防误触保护） |
| `--all-businesses` | 明确允许跨多个业务目录批量整理（未指定 `--business` 且检测到多个业务草稿时必需） | `--all-businesses` | 关闭 |
| `--version` | 待处理的脚本程序版本号 | `--version 1.3.31` | 全部版本 |
| `--product-child` | 项目化业务子目录（仅用于 `07_projectized`） | `--product-child 350001_law` | 无 |
| `--date` | 归档到 `backup/` 的备份目录日期（YYYYMMDD） | `--date 20260909` | 当天日期 |
| `--dry-run` | 仅执行扫描、校验与方言转换，输出计划，**不修改任何文件** | `--dry-run` | 关闭 |
| `--allow-comment-loss` | 仅在人工确认接受翻译器丢失/置空 DDL 表或列注释时显式放行（默认严格拦截） | `--allow-comment-loss` | 关闭 |
| `--verbose`, `-v` | 输出详细计划列表与分表 YAML Unified Diff | `-v` | 关闭 |
| `--database-root` | `saas-database` 仓库根路径 | `--database-root /path/to/saas-database` | 自动检测 |

## 标准工作流程

### 1. 确认上下文与前置检查
- 确认当前处于 `saas-database` 仓库规范分支（通常为 `huazhi` 分支）。
- 确认用户要整理的目标范围：
  - 运行侧（`industry` 行业应用 或 `operate` 运营支撑门户）
  - 业务目录（如 `01_standard`、`04_complex_charge` 等）
  - 程序版本（如 `1.3.31`、`3.0.8.4` 等）

### 2. 必须先执行 `--dry-run` 预览
在执行任何真实写入或移动前，**必须**先带 `--dry-run --verbose` 执行一次：
```bash
bsq-sql-organize --platform <platform> --business <business> --version <version> --dry-run --verbose
```
核对：
1. `SqlCheckRunner` 与内置 Groovy 兼容性校验是否通过（语法规范、命名格式、分表规则；拦截自定义 Groovy 变量/赋值、多行 `notExist`/`miss*`，以及翻译后出现的 `if (null)`、判重/SQL 条数丢失或 DDL 表/列注释丢失）。
2. 生成的目标方言列表是否与对应 `<门类>/tool/config/sys-config.table` 一致（例如运营支撑门户仅配置 `mysql,h2`，`oracleDatabaseDirList` 为空，不应提交 `_ORACLE_` 源稿）。
3. 编排的 Flyway 序号 `V{version}_{product}_00_{seq}__...` 是否紧跟现有序号。
4. 归档的目标路径是否正确（`backup/<business>/[child]/<YYYYMMDD>/`）。
5. 若有分表规则变化，检查控制台打印的 `saas-sharding.yml.vm` Unified Diff。
6. 对每个生成方言分别检查关键条件、成功/失败分支和 SQL 执行顺序。预检通过只说明工具校验通过，不代替转换产物行为验证。

业务目录和版本参数仍可能选中同目录的其他源稿。预检报错时先核对错误文件是否属于本次交付。若运营支撑门户等目录因无关的 Oracle 草稿与目标方言不匹配而失败，保留原目录，用隔离副本保留同一基线及方言配置，并让扫描范围内只包含本次源稿，再走相同的预检和转换流程。逐个核对生成计划的源稿和各方言产物。正式归档也须使用同一份源稿清单，执行前核对计划中的写入和移动范围。

在验收结论中列出实际核对的源稿、转换通过的方言、实际执行的方言及断言数。单独验证通过的结论仅覆盖这批源稿，目录级失败应注明具体阻塞文件及方言原因。

### 3. 正式整理并归档
经用户确认或核对无误后，去掉 `--dry-run` 参数执行实际整理：
```bash
bsq-sql-organize --platform <platform> --business <business> --version <version>
```
整理完成后，对**每一个生成方言**的产物逐一与源稿对比，核对条件、失败分支、SQL 条数及执行顺序，以及字段类型、长度和表/列注释。为含条件迁移的脚本添加回归验证，覆盖前置迁移已执行时成功更新、前置数据缺失时明确失败且无部分更新；验证成功和失败路径都要检查实际转换产物，不能只验证源稿或预检。若因翻译器限制导致列注释变空（`COMMENT ''`）或省略 `COMMENT ON COLUMN`，默认会被拦截；仅在人工确认不影响交付且决定放行时，才可显式附加 `--allow-comment-loss`。

转换行为回归至少验证条件分支归属和异常传播。例如源稿在前置迁移存在时执行更新，前置数据缺失时抛错；须确认生成方言没有把更新移进相反的 `notExist` 分支，也没有丢失 `throw`。失败用例还须确认事务或执行方式不会留下部分更新。

### 版本占用、归档与收据核对

提交前再次查询最新远端变更并核对各目标方言的编号分配，至少覆盖 MySQL 与 H2。不得仅依赖本地预检时观察到的最大编号。确认最终迁移编号没有被并发提交占用后，逐一核对源稿归档内容与生成产物对应的源内容一致，且归档源稿、各方言产物和计划中的编号一一对应。

同时检查 `.organize_receipt.json` 的状态、差异和仓库忽略规则，明确本次收据是否属于应提交交付内容，并按仓库既有策略处理；不能无检查地遗漏或暂存运行收据。提交前复查完整变更范围，确认没有纳入无关脚本、生成物或他人改动。

### 4. 出现错误或需修改时：一键撤销
如果整理后发现脚本业务内容写错、漏加字段或需要修改：
```bash
bsq-sql-organize --undo
```
工具先根据 v2 收据核对全部相关文件的内容摘要和存在状态；新草稿、生成物或配置被修改、备份缺失时，列出冲突并停止，不执行部分撤销。核对通过后恢复最近一批归档前的文件内容，包括 `schema_version.sql` 的编码与换行；若存在上一批收据，会自动恢复至 `.organize_receipt.json`（每次 `--undo` 只撤销最近一批，不会自动连环撤销）。旧版收据缺少校验信息，不自动撤销，应保留现场并人工核对恢复。

`--undo --dry-run` 暂不支持，组合使用会拒绝并保持文件不变，不会忽略预览参数执行撤销。

### 5. 分层报告整理与运行结果

交付时分别报告以下状态，不将前一层结果推断为后一层完成：

1. **归档**：源稿是否已按预期归档，编号及源稿/产物对应关系是否核对。
2. **本地执行**：各方言成功和失败路径是否经本地验证，实际覆盖到哪些数据库或执行器。
3. **实库同步**：目标库是否已执行迁移，以及对应模板是否已同步。
4. **账号可见**：使用目标登录账号复核菜单层级、顺序、功能项和授权是否可见。

未执行的层级明确标为未验证，并说明所需环境或账号。归档或本地断言通过不表示实库同步、模板发布或账号可见已完成。

## 硬约束与安全保护

1. **先 `--dry-run` 预览**：严禁在未 `--dry-run` 验证的情况下直接执行正式整理，避免因脚本存在语法错误或序号冲突导致脏写入。
2. **多业务防误触拦截**：未指定 `--business` 时，若检测到多个业务目录存在草稿，CLI 会主动拦截并列出业务清单，杜绝误动他人草稿。
3. **极速批处理（Batch Mode）**：内置 Java 桥接采用单进程批处理；实际耗时受脚本数量和运行环境影响，以本次结果为准。
4. **事务与收据保护**：文件写入与收据更新共用异常恢复边界；收据写入失败也恢复之前内容。整理成功记录 v2 `.organize_receipt.json`，并自动链式保留最近 5 批 v2 收据，避免再次整理直接抹掉旧批次 `--undo` 入口；若根目录已存在收据，`--dry-run` 与正式整理都会输出 `[WARN]` 提示。撤销前检查后续修改，撤销失败尝试恢复撤销前状态。回滚失败会报告具体路径，须保留现场，不能直接重跑；这不是数据库事务，也不保证断电或强制终止时的崩溃恢复。
5. **Groovy 转换器兼容与产物完整性拦截**：针对 `.groovy` 源稿，工具在校验和规划阶段自动拦截自定义变量/赋值与多行 `notExist`/`miss*` 写法，并在翻译完成后校验产物未出现异常 `if (null)`、判重块与核心 SQL 条数未减少、且 DDL 表/列注释未丢失或被置空（MySQL/TDSQL 空 `COMMENT ''`、Oracle 丢失 `COMMENT ON COLUMN`）；若触发拦截，须改用转换器兼容的单行 DSL 写法后再重新整理，或仅在人工确认后显式传 `--allow-comment-loss`。
