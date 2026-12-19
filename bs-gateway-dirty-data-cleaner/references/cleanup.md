### Step 4a：生成 SQL 脚本（默认）
用逻辑表名 + `transaction_date` 范围条件，TDSQL 代理自动路由到所有相关分片，**一组语句覆盖整个日期范围**（不需逐月拆分）。删除顺序固定：

下方给出明细预检示例。交付完整脚本时，对后续七条 DELETE 分别复用完整 WHERE 条件生成 COUNT，先列出七张表的待删行数，再执行清理和重置。

```sql
-- 清理指定采集任务在 [:DATE_FROM, :DATE_TO) 内的数据

-- 预检示例，其他表复用各自 DELETE 的完整 WHERE 条件计算 COUNT
SELECT COUNT(*) AS item_cnt FROM gwb_original_item
 WHERE transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'
   AND pid IN (SELECT rec_id FROM gwb_original_data
               WHERE scene_id=:SCENE_ID AND system_id=:SYSTEM_ID
                 AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'
                 AND data_source_index_id IN (
                   SELECT rec_id FROM gwb_original_index
                   WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
                     AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'));

-- 1) 明细子表（无 LIST 子表的场景删 0 行）
DELETE FROM gwb_original_item
 WHERE transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'
   AND pid IN (SELECT rec_id FROM gwb_original_data
               WHERE scene_id=:SCENE_ID AND system_id=:SYSTEM_ID
                 AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'
                 AND data_source_index_id IN (
                   SELECT rec_id FROM gwb_original_index
                   WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
                     AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'));

-- 2) 会话（非分表，按 index 的 session_id 定位）
DELETE FROM gwb_data_source_session
 WHERE rec_id IN (SELECT DISTINCT session_id FROM gwb_original_index
                  WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
                    AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO')
   AND rec_id NOT IN (
     SELECT session_id FROM gwb_original_index
     WHERE session_id IS NOT NULL
       AND (gather_id IS NULL OR gather_id<>:GATHER_ID
         OR scenario_id IS NULL OR scenario_id<>:SCENE_ID
         OR system_id IS NULL OR system_id<>:SYSTEM_ID
         OR transaction_date IS NULL OR transaction_date<DATE ':DATE_FROM'
         OR transaction_date>=DATE ':DATE_TO'));

-- 3) 批次（非分表）
DELETE FROM gwb_data_source_batch
 WHERE rec_id IN (SELECT DISTINCT batch_id FROM gwb_original_index
                  WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
                    AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO')
   AND rec_id NOT IN (
     SELECT batch_id FROM gwb_original_index
     WHERE batch_id IS NOT NULL
       AND (gather_id IS NULL OR gather_id<>:GATHER_ID
         OR scenario_id IS NULL OR scenario_id<>:SCENE_ID
         OR system_id IS NULL OR system_id<>:SYSTEM_ID
         OR transaction_date IS NULL OR transaction_date<DATE ':DATE_FROM'
         OR transaction_date>=DATE ':DATE_TO'));

-- 4) 数据主表（分表，逻辑表名自动路由）
DELETE FROM gwb_original_data
 WHERE scene_id=:SCENE_ID AND system_id=:SYSTEM_ID
   AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO'
   AND data_source_index_id IN (
     SELECT rec_id FROM gwb_original_index
     WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
       AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO');

-- 5) 索引表（分表，最后删）
DELETE FROM gwb_original_index
 WHERE gather_id=:GATHER_ID AND scenario_id=:SCENE_ID AND system_id=:SYSTEM_ID
   AND transaction_date>=DATE ':DATE_FROM' AND transaction_date<DATE ':DATE_TO';
```

重采进度重置（默认全量）：
```sql
-- ---- A. 断点续采进度（必须删，否则重采不回补历史）----
DELETE FROM gwb_gather_page_record
 WHERE gather_id=:GATHER_ID AND system_id=:SYSTEM_ID;

-- ---- B. 采集日志（可选，默认清理；按业务日期范围限定）----
DELETE FROM gwb_gather_log
 WHERE gather_id=:GATHER_ID AND system_id=:SYSTEM_ID
   AND bus_start_date>=DATE ':DATE_FROM' AND bus_start_date<DATE ':DATE_TO';
```

执行前核对采集任务运行状态，避免清理期间新增索引改变共享关系。预检、删除和核对复用同一目标集合。目标 TDSQL 版本对跨分片子查询的支持须在执行前验证，受限时先固定目标主键集合并核对，不改用更宽的场景条件。

脚本头/尾加事务提示：
```sql
-- ⚠️ 执行前：① 已备份 ② 确认本批数据可重新采集 ③ 建议在事务内执行，核对行数无误再 COMMIT，有疑问则 ROLLBACK。
-- START TRANSACTION;  -- (MySQL 客户端)
-- ... 上述 DELETE ...
-- 删除前保留目标主表与索引的主键集合，删除后分别按该集合核对为 0
-- 同时核对范围外记录及保留的共享会话、批次仍存在
-- COMMIT;   -- 行数不符或有疑问则 ROLLBACK;
```
