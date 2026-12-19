### Step 2：探测实际有数据的物理月表
先列出库里实际存在的按月分表，再确认哪些月份对该主题有数据。

1) 列出物理月表（**MySQL**）：
```sql
SELECT table_name FROM information_schema.tables
WHERE table_schema = DATABASE()
  AND (table_name LIKE 'rec_recon_result_%'
    OR table_name LIKE 'rec_check_data_%'
    OR table_name LIKE 'rec_recon_susp_%')
ORDER BY table_name;
```
**Oracle** 版（查 `user_tables`，表名大写，`_` 加 `ESCAPE`）：
```sql
SELECT table_name FROM user_tables
WHERE table_name LIKE 'REC\_RECON\_RESULT\_%' ESCAPE '\'
   OR table_name LIKE 'REC\_CHECK\_DATA\_%' ESCAPE '\'
   OR table_name LIKE 'REC\_RECON\_SUSP\_%' ESCAPE '\'
ORDER BY table_name;
```

2) 对三类表分别探测，再取有数据月份的并集。不能仅根据结果表有数据的月份决定是否检查核对/疑点表，否则会漏掉“尚未产生结果”或部分失败留下的数据。

从上一步实际表名中严格筛选 `rec_recon_result_YYYYMM`、`rec_check_data_YYYYMM`、`rec_recon_susp_YYYYMM` 及有效月份。用户指定范围时只取相交月份；未指定时覆盖所有实际存在的月份，不能按主题创建时间排除历史业务数据。表多时按适度批次使用 `UNION ALL`，每行包含真实表名和月份，避免一个结果为零就跳过其他表。

以下示例针对指定日期范围；只生成实际存在表的分支，日期值按目标方言填写：

```sql
SELECT table_name, ym, cnt FROM (
  SELECT 'rec_recon_result_202601' AS table_name, '202601' AS ym, COUNT(*) AS cnt
  FROM rec_recon_result_202601
  WHERE theme_id = :THEME_ID AND transaction_date >= DATE ':DATE_FROM' AND transaction_date < DATE ':DATE_TO'
  UNION ALL
  SELECT 'rec_check_data_202601', '202601', COUNT(*) FROM rec_check_data_202601
  WHERE theme_id = :THEME_ID AND transaction_date >= DATE ':DATE_FROM' AND transaction_date < DATE ':DATE_TO'
  UNION ALL
  SELECT 'rec_recon_susp_202601', '202601', COUNT(*) FROM rec_recon_susp_202601
  WHERE theme_id = :THEME_ID AND transaction_date >= DATE ':DATE_FROM' AND transaction_date < DATE ':DATE_TO'
) counts_by_table WHERE cnt > 0 ORDER BY ym, table_name;
```

保留“表名 + 月份 + 范围 + 行数”的待删清单，据此生成删除，不假设三类表在同一月份都存在。三类月表全为零仍需独立检查请求范围内的任务、日志和疑点处理等非分表数据；全部待处理对象都为空时报告无数据，不生成无意义变更。
