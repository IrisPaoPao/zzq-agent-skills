# 验证库路由映射与工作区配置规范

本 Skill 采用**凭据单点存储 + 无密码路由内置**的设计：
- **所有真实连接串、账号与密码**：只存放在本机 `usql` 私有配置文件中（macOS：`~/Library/Application Support/usql/config.yaml`，Linux：`~/.config/usql/config.yaml`，权限 `0600`），不额外维护第二份含凭据的配置文件。
- **路由映射表**：直接维护在本文档中（**只写无密码别名与默认基线，严禁写入 IP、端口、库名、账号、密码或连接串**）。

---

## 1. 无密码验证库路由映射表

查找目标库顺序：**先按 `(platform, busProduct, dialect)` 命中下方的「产品级覆盖」，未命中则回退「门类默认」**。  
若映射出的 `usql_alias` 在本机 `usql` 配置中不存在，**必须立即停止并提示用户在 `usql` 配置中补充或修改下表别名**，严禁猜测其他别名。

### 门类默认映射（`defaults`）

| 门类（`platform`） | 方言（`dialect`） | `usql_alias` | 默认 `baseLine` | 说明 |
| --- | --- | --- | --- | --- |
| `industry`（行业应用） | `mysql` | `dev_tdsql_saas02` | `1` | 行业应用默认 MySQL 验证库（`saas_02`） |
| `industry`（行业应用） | `oracle` | `verify_industry_oracle` | `1` | 行业应用默认 Oracle 验证库（`dev_oracle` PDB 独立验证用户 `VERIFY_SAAS_ORA`） |
| `operate`（运营支撑门户） | `mysql` | `verify_operate_mysql` | `1` | 运营支撑门户默认及综合收费验证库（`oper_test_lyq`，仅验证 MySQL） |

### 产品级覆盖（`products`）

仅当某产品有独立验证库时在此添加；未列出的产品自动走上面的门类默认映射。

| `busProduct` | 门类（`platform`） | 方言（`dialect`） | `usql_alias` | 默认 `baseLine` | 说明 |
| --- | --- | --- | --- | --- | --- |
| `04_complex_charge` | `industry` | `mysql` | `verify_zhsf_mysql` | `1` | 综合收费专用行业 MySQL 验证库（`zhsf_wzd_2025`） |
| `04_complex_charge` | `industry` | `oracle` | `verify_zhsf_oracle` | `1` | 综合收费专用行业 Oracle 验证库（`ZHSF_WZD_2025`） |

> **如何配置/调整：**  
> 1. 在 `~/Library/Application Support/usql/config.yaml`（或 Linux `~/.config/usql/config.yaml`）中按上面的 `usql_alias` 配好对应数据库连接（格式参见 `bs-database-query` 的 `references/setup.md`）；  
> 2. 或者直接修改本表中的 `usql_alias` 列，改为你本机 `usql` 配置文件里已有的别名（例如已有专用别名时直接指过去）。

---

## 2. `saas-database` 工作区真实路径与执行方式

| 门类 | 启动目录 | 配置文件 | 执行命令 |
| --- | --- | --- | --- |
| 行业应用（`industry`） | `行业应用/nontax-flyway-db/nontax-flyway-db-1.0.3/` | `行业应用/nontax-flyway-db/nontax-flyway-db-1.0.3/config/db.properties` | macOS/Linux：`sh bin/start <version>`<br>Windows：`bin\start.bat <version>` |
| 运营支撑门户（`operate`） | `运营支撑门户/nontax-flyway-db/nontax-flyway-db-1.0.3/` | `运营支撑门户/nontax-flyway-db/nontax-flyway-db-1.0.3/config/db.properties` | macOS/Linux：`sh bin/start <version>`<br>Windows：`bin\start.bat <version>` |

---

## 3. 工作区 `db.properties` 备份、内存派生与还原流程

在修改 `<启动目录>/config/db.properties` 前，必须先备份到仓库外临时路径，并确保任意退出路径都能立即还原：

```bash
DB_PROPS="<启动目录>/config/db.properties"
BACKUP_FILE="$(mktemp -t saas_db_props.XXXXXX)"
cp "$DB_PROPS" "$BACKUP_FILE"

cleanup() {
  if [ -f "$BACKUP_FILE" ]; then
    cp "$BACKUP_FILE" "$DB_PROPS"
    rm -f "$BACKUP_FILE"
  fi
}
trap cleanup EXIT
```

切换到目标验证库时（**仅在内存中从本机 `usql` 配置解析并派生，绝不打印或落盘到日志/文档**）：

1. **数据源 5 个字段**（保证前后 `usql` 查库与 `bin/start` 跑脚本连接完全一致的库）：
   - 注释掉原 `db.properties` 中当前生效的 `db.type` / `db.driverClassName` / `db.url` / `db.username` / `db.password`（避免同名 key 覆盖冲突）；
   - 由目标 `usql_alias` 对应的 `usql` 配置在内存中派生写入：
     - MySQL：`db.type=mysql`，`db.driverClassName=com.mysql.cj.jdbc.Driver`（或沿用仓库 `db.properties` 现有驱动类），`db.url=jdbc:mysql://<HOST>:<PORT>/<DATABASE>?...`，`db.username=<USER>`，`db.password=<PASSWORD>`；
     - Oracle：`db.type=oracle`，`db.driverClassName=oracle.jdbc.driver.OracleDriver`（或沿用仓库 `db.properties` 现有驱动类），`db.url=jdbc:oracle:thin:@//<HOST>:<PORT>/<SERVICE_NAME>`（或原库采用的 `:SID` 格式），`db.username=<USER>`，`db.password=<PASSWORD>`。
2. **四项运行参数**（必须同步核对并更新或补齐；若原文件如运营门户缺少 `baseLine` 则补齐）：
   - `busProduct=<目标产品目录名，如 04_complex_charge>`
   - `version=<目标版本号，如 3.0.8.7>`
   - `baseLine=<已核对的整数基线，如 1，严禁写成 1.0>`
   - `isCloseWindowOnSucc=true`

---

## 4. 执行后核验清单

1. 还原 `<启动目录>/config/db.properties` 并删除仓库外临时备份文件；
2. 执行 `git status --short` / `git diff`，确认 `config/db.properties` 无任何残留修改，且启动产生的 `logs/` 文件未被误纳入暂存或提交；
3. 终端输出、日志及回复中不得回显任何账号、密码或带凭据的连接串。
