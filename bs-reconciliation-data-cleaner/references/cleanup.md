### Step 4a：生成 SQL 脚本（默认）
对探测到有数据的每个月，逐月生成分表 DELETE；非分表表各一条。删除顺序见下（先子后主、策略最后 UPDATE）。

下例仅用于用户明确要求“整主题清理”，以月份 `202506`、`202512` 为例（实际按 Step 2 的待删清单替换）。指定日期范围时必须为每张有日期列的表添加同一范围条件，不能直接使用下面的整主题 SQL。`:THEME_ID` 用字符串真值：

```sql
-- ⚠️ 执行前：① 已备份 ② 确认本主题数据可重新对账 ③ 建议在事务内执行，核对行数无误再 COMMIT，有疑问 ROLLBACK。
-- START TRANSACTION;  -- (MySQL 客户端)

-- ===== A. 按月分表（逐月，月份以库内实际物理表为准）=====
-- 1) 对账结果表
DELETE FROM rec_recon_result_202506 WHERE theme_id = :THEME_ID;
DELETE FROM rec_recon_result_202512 WHERE theme_id = :THEME_ID;
-- 2) 核对数据表
DELETE FROM rec_check_data_202506  WHERE theme_id = :THEME_ID;
DELETE FROM rec_check_data_202512  WHERE theme_id = :THEME_ID;
-- 3) 对账疑点表
DELETE FROM rec_recon_susp_202506  WHERE theme_id = :THEME_ID;
DELETE FROM rec_recon_susp_202512  WHERE theme_id = :THEME_ID;

-- ===== B. 任务 / 进度 / 日志（非分表）=====
DELETE FROM rec_reconciliation_task     WHERE theme_id = :THEME_ID;
DELETE FROM rec_recon_progress_log       WHERE theme_id = :THEME_ID;
DELETE FROM rec_reconciliation_log       WHERE theme_id = :THEME_ID;
DELETE FROM rec_reconciliation_progress  WHERE theme_id = :THEME_ID;
DELETE FROM rec_recon_prog_appe          WHERE theme_id = :THEME_ID;

-- ===== C. 疑点处理 / 关联（非分表）=====
DELETE FROM rec_suspicious_processe_item WHERE theme_id = :THEME_ID;
DELETE FROM rec_suspicious_relate_data   WHERE theme_id = :THEME_ID;

-- ===== D. 疑点策略（重置进度日期，非删除！）=====
UPDATE rec_suspicious_strategy SET progress_date = NULL WHERE theme_id = :THEME_ID;

-- 核对：SELECT COUNT(*) FROM rec_recon_result_202506 WHERE theme_id = :THEME_ID;  -- 应返回 0
-- COMMIT;   -- 行数不符或有疑问则 ROLLBACK;
```

> 用户指定日期范围时，按月分表的 DELETE 必须加 `AND transaction_date >= DATE ':DATE_FROM' AND transaction_date < DATE ':DATE_TO'`。非分表须核对真实业务日期列，不能把创建时间当业务日期；有匹配日期列则限定范围，没有直接范围字段时说明无法安全按日期直删，不自动扩为整主题删除。疑点策略进度是整主题状态，局部日期清理不自动置空，须明确其重跑影响并取得该范围的授权。
