# 菜单只读查询示例

按目标库确认的列名、方言和业务键调整查询。填写并转义参数，显式选择所需字段，将要复用的雪花主外键转换成字符串，按查询添加合适的行数限制。以下 SQL 分别调用，核对 JSON 中中文编码。MySQL 的 bit 字段可用 `+0` 转成数值。产品包查询先查目标库元数据和状态字典，再按功能或功能项的实际关联键核对。

## usql 调用

```bash
usql -X -w -q -J -v ON_ERROR_STOP=1 '<已核对连接名>' -f '<单条查询.sql的绝对路径>'
```

## 查重

```sql
SELECT rec_id, name, code, function_code, parent_id, rec_created_time
FROM auth_temp_function
WHERE code = '<目标code>' OR name = '<目标名称>';
```

## 产品包绑定

```sql
-- 某功能绑定的产品包及功能关系
SELECT CAST(p.rec_id AS CHAR) AS product_id, p.product_code, p.product_name,
       p.product_release_state, CAST(pf.function_id AS CHAR) AS function_id, pf.function_code
FROM oper_res_product p
JOIN oper_res_product_function pf ON pf.product_id = p.rec_id
WHERE pf.function_id = <function_id>;

-- 某功能项绑定的产品包关系
SELECT CAST(p.rec_id AS CHAR) AS product_id, p.product_code, p.product_name,
       CAST(pfi.function_id AS CHAR) AS function_id,
       CAST(pfi.function_item_id AS CHAR) AS function_item_id
FROM oper_res_product p
JOIN oper_res_product_function_item pfi ON pfi.product_id = p.rec_id
WHERE pfi.function_id = <function_id>
  AND pfi.function_item_id = <function_item_id>;
```

## 参照功能与关联

```sql
-- 查参照功能（按 name 精确再模糊）
SELECT * FROM auth_temp_function WHERE name = '差异数据手动处理';

-- 拉取它的 5 表关联数据
SELECT * FROM auth_temp_function_product WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_application_function WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_permission WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_group_permission WHERE permission_id IN (SELECT rec_id FROM auth_temp_permission WHERE function_id = <参照ID>);
```

## 应用模板候选

```sql
SELECT CAST(a.rec_id AS CHAR) AS app_id, a.code, a.name
FROM auth_temp_application a
ORDER BY a.code, a.rec_id;
```

## 同级末尾排序

```sql
-- function 表
SELECT COALESCE(MAX(display_sort), 0) + 1 FROM auth_temp_function
WHERE parent_id = <目标父级>;

-- permission 表（按每个 app_id 分别计算）
SELECT COALESCE(MAX(display_sort), 0) + 1 FROM auth_temp_permission
WHERE parent_id = <permission父级> AND app_id = <目标app_id>;
```

## 全表功能编号

```sql
-- 必须通过 usql 执行查询，以实际结果为准
SELECT CAST(COALESCE(MAX(CAST(SUBSTRING(function_code, 2) AS UNSIGNED)), 0) AS CHAR) AS max_fcode_number
FROM auth_temp_function
WHERE function_code REGEXP '^F[0-9]+$';
```

## 模板角色绑定

```sql
SELECT CAST(m.rec_id AS CHAR) AS permission_id, CAST(g.rec_id AS CHAR) AS group_id,
       g.code, COUNT(gp.rec_id) AS binding_count
FROM auth_temp_permission m
JOIN auth_temp_group g ON g.app_id = m.app_id AND g.code = '<已确认角色编码>'
LEFT JOIN auth_temp_group_permission gp ON gp.permission_id = m.rec_id AND gp.group_id = g.rec_id
WHERE m.app_id = <app_id> AND m.function_id = <function_id>
GROUP BY m.rec_id, g.rec_id, g.code;
```
