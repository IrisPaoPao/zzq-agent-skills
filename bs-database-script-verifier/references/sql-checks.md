# 验证前后只读核查 SQL 模板

所有验证库状态查询统一通过 `bs-database-query`（`usql`）执行方言原生只读 SQL：

```bash
usql -X -w -q -J -v ON_ERROR_STOP=1 '<已核对的usql连接别名>' -c "<SQL>"
```

严禁使用临时 Java/JDBC 脚本调用通用元数据接口做全库扫描（MySQL 易超时，旧 Oracle JDBC 驱动调 `Connection.getSchema()` 会抛 `AbstractMethodError`）。

---

## 1. 确认当前库 / Schema 归属

- **MySQL**
  ```sql
  SELECT DATABASE() AS current_schema;
  ```
- **Oracle**
  ```sql
  SELECT SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') AS current_schema FROM dual;
  ```

---

## 2. 核查迁移历史与基线（`*_SCHEMA_VERSION`）

> 注意版本号格式区分：
> - 文件名中常见下划线写法：`V3.0.8.7_990000_00_24__...`
> - `*_SCHEMA_VERSION` 表中存储的是点分全版本号：`3.0.8.7.990000.00.24`

### MySQL（元数据查询限定到当前 schema）

```sql
-- 1) 查看目标产品的最近迁移记录与基线情况
SELECT installed_rank, version, description, script, installed_on, success
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
ORDER BY installed_rank DESC
LIMIT 20;

-- 2) 检查是否存在待验版本（应为空）
SELECT installed_rank, version, script, success
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
WHERE version = '<FULL_VERSION_DOTTED>';

-- 3) 检查是否存在失败记录（success = 0）
SELECT installed_rank, version, description, script, installed_on
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
WHERE success = 0
ORDER BY installed_rank DESC;
```

### Oracle（必须对小写列名使用双引号）

Oracle 下 Flyway 历史表的表名通常为大写（如 `COMPLEX_CHARGE_SCHEMA_VERSION`），但内部列名是小写，查询时必须加双引号：

```sql
-- 1) 查看目标产品的最近迁移记录
SELECT "installed_rank", "version", "description", "script", "installed_on", "success"
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
ORDER BY "installed_rank" DESC
FETCH FIRST 20 ROWS ONLY;

-- 2) 检查是否存在待验版本（应为空）
SELECT "installed_rank", "version", "script", "success"
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
WHERE "version" = '<FULL_VERSION_DOTTED>';

-- 3) 检查是否存在失败记录（"success" = 0）
SELECT "installed_rank", "version", "description", "script", "installed_on"
FROM <PRODUCT_PREFIX>_SCHEMA_VERSION
WHERE "success" = 0
ORDER BY "installed_rank" DESC;
```

> 若目标库为旧版 Oracle（不支持 `FETCH FIRST`），改用子查询包裹 `WHERE ROWNUM <= 20`。

---

## 3. 核查目标对象现状（执行前无结果 / 执行后已生效）

### MySQL（限定 `TABLE_SCHEMA = DATABASE()` 与 `TABLE_NAME`）

```sql
-- 检查表是否存在
SELECT TABLE_NAME, TABLE_COMMENT
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = '<TABLE_NAME_UPPER_OR_ACTUAL>';

-- 检查字段定义与列注释
SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_COMMENT
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = '<TABLE_NAME>'
  AND COLUMN_NAME IN ('<COL_1>', '<COL_2>');

-- 检查索引是否存在
SELECT INDEX_NAME, COLUMN_NAME, NON_UNIQUE, SEQ_IN_INDEX
FROM INFORMATION_SCHEMA.STATISTICS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = '<TABLE_NAME>'
  AND INDEX_NAME = '<INDEX_NAME>';
```

### Oracle（限定目标表与列，跨 schema 改查 `ALL_*` 视图）

```sql
-- 检查表是否存在（当前登录用户即表所有者时用 USER_*；跨 schema 改用 ALL_TABLES WHERE OWNER = '<SCHEMA>'）
SELECT TABLE_NAME
FROM USER_TABLES
WHERE TABLE_NAME = UPPER('<TABLE_NAME>');

-- 检查字段定义与列注释
SELECT c.COLUMN_NAME, c.DATA_TYPE, c.DATA_LENGTH, c.DATA_PRECISION, c.DATA_SCALE,
       c.NULLABLE, cc.COMMENTS
FROM USER_TAB_COLUMNS c
LEFT JOIN USER_COL_COMMENTS cc
  ON cc.TABLE_NAME = c.TABLE_NAME AND cc.COLUMN_NAME = c.COLUMN_NAME
WHERE c.TABLE_NAME = UPPER('<TABLE_NAME>')
  AND c.COLUMN_NAME IN (UPPER('<COL_1>'), UPPER('<COL_2>'));

-- 检查索引是否存在
SELECT i.INDEX_NAME, i.UNIQUENESS, ic.COLUMN_NAME, ic.COLUMN_POSITION
FROM USER_INDEXES i
JOIN USER_IND_COLUMNS ic ON ic.INDEX_NAME = i.INDEX_NAME
WHERE i.TABLE_NAME = UPPER('<TABLE_NAME>')
  AND i.INDEX_NAME = UPPER('<INDEX_NAME>');
```

---

## 4. 数据变更类脚本（`INSERT` / `UPDATE` / `DELETE`）

- 按待验脚本里的精确业务主键或幂等 `notExist(...)` 条件构造等价 `SELECT` 查询。
- 执行前确认待插数据**不存在**（或待更新字段仍为旧值）；
- 执行后确认新记录**已存在**（或目标字段已更新为预期值），同时注意用 `CAST(rec_id AS CHAR)` / `TO_CHAR(rec_id)` 防止 19 位雪花 ID 在 JSON 解析中丢失精度。
