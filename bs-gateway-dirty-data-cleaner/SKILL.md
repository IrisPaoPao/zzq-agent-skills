---
name: bs-gateway-dirty-data-cleaner
description: 按采集任务与业务日期清理 saas-data-gateway 的 gwb 数据并重置重采进度。默认生成 SQL，实际删除须明确授权。用于网关重采，不处理对账主题清理或场景注册。
---

# 数据网关脏数据清理 + 重采 / Data Gateway Dirty-Data Cleanup + Re-collect

## Functionality / 功能说明

针对数据网关（saas-data-gateway）某采集任务入库的脏数据，自动完成：**解析采集任务 ID → 探测实际有数据的月份 → 生成/执行清理 SQL（删脏数据 + 重置采集进度），让任务可重新采集回填**。

清理对象与顺序固定（不可乱）：
1. `gwb_original_item`（明细子表，无 LIST 子表的场景删 0 行）
2. `gwb_data_source_session`（会话，非分表，按 index 的 session_id 定位）
3. `gwb_data_source_batch`（批次，非分表）
4. `gwb_original_data`（数据主表，分表）
5. `gwb_original_index`（索引表，分表，最后删）

重采进度重置（默认全量）：
- `gwb_gather_page_record`（断点续采进度，**必须删**，否则重采只从断点往后、不回补历史）
- `gwb_gather_log`（采集日志，展示用，可选，默认清理）

> 详见 `references/table-map.md`：表→列→分片速查、删除顺序理由、`scenario_id` vs `scene_id` 列名陷阱。

## Input / 输入

- **采集任务标识**（二选一，skill 自动判断）：
  - 采集任务中文名（`gwb_gather_config.gather_name`，模糊匹配）或 `rec_id`；或
  - 场景中文名（`gwb_scene.name`）或 `rec_id`，由场景反查该场景下的采集任务让你选。
- **业务日期范围** `:DATE_FROM` ~ `:DATE_TO`（左闭右开，如 `2026-02-01` ~ `2026-06-01`）。
- **执行模式**（复用用户已明确的选择，未指定则只生成 SQL）：
  - 生成 SQL 脚本（默认，安全）；或
  - 执行前预检（执行能力须单独验证）。

## 关键约束（必须遵守）

- **连接定位**：实际查库统一使用 `bs-database-query`，先由运行环境和 Nacos 定位 usql 连接名，再确认 schema 与目标表。用户明确提供连接名时复用该选择；不按历史环境猜测，不查不到就换库。
- **TDSQL 分布式库，用逻辑表名让代理自动路由**：目标库是 TDSQL，`gwb_original_{index,data,item}` 按 `transaction_date` 分片。**直接用逻辑表名** `gwb_original_index` / `gwb_original_data` / `gwb_original_item` 查询和删除，加上 `transaction_date` 范围条件，TDSQL 代理会自动路由到对应分片。**绝不能用物理分片名** `gwb_original_index_tdsql_subp202602` 之类——代理会报 `Table does not exist`（实测确认）。`information_schema.tables` 里虽然能看到 `tdsql_subp*` 物理分片名，但那是底层分片、不可直接查询。
- **列名陷阱**：`gwb_original_index` / `gwb_data_source_batch` 用 `scenario_id`；`gwb_original_data` 用 `scene_id`。两者含义一致（都 = `gwb_scene.rec_id`）但列名不同，复制 SQL 时勿混。
- **执行能力边界**：生成 SQL 为默认模式；用户要求执行多表清理时，按 `bs-database-query` 核对目标数据库和事务范围，使用同一次 `usql -X -w -q -v ON_ERROR_STOP=1 -1 '<连接名>' < '<脚本路径>'`。0.21.4 禁止用 `-1 -f` 执行事务脚本；先确认事务表和跨分片限制，不支持所需原子性时说明限制，不拆成逐条提交。
- **采集任务→场景的关联**：`gwb_gather_config` 无 scene_id 列，需经 `system_id → gwb_docking_system.scene_id → gwb_scene.rec_id` 解析出 `scenario_id`。
- **任务范围**。索引表始终限定 `gather_id`、场景、系统和业务日期。主表通过 `data_source_index_id` 关联该索引集合，兼容主表没有 `gather_id` 列或旧值为空的情况。索引归属缺失的记录单独列出，不能扩大到整个场景或系统清理。
- **共享父记录**。会话和批次仅删除目标索引引用且没有范围外索引引用的记录。范围外包括其他任务、其他场景/系统、日期范围外及归属为空的索引。共享记录保留并在交付中说明。
- **重采起始日期** = `gwb_gather_config.start_time`；删了 `gwb_gather_page_record` 后下次执行即从 start_time 重头采。
- **雪花 id 精度陷阱（致命）**：`rec_id` / `system_id` 等是 19 位雪花 id，JSON 中的大整数会被 JS 浮点截断（如真实 `6203537512649891840` 被显示成 `6203537512649892000`，末 4 位失真）。**绝不能用返回的数字 id 拼后续 SQL**，否则查询条件错误、删错或删不到。解析 ID 时必须额外 `SELECT CAST(rec_id AS CHAR) ...` 取字符串真值，后续所有 SQL 都用字符串真值（数字列直接写裸数字字面量即可，MySQL 会按数值比较；务必用 CAST 出来的字符串，不要用截断后的数字）。

## Processing Flow / 处理流程

### Step 0：确认目标库
先按 `bs-database-query` 完成环境 → Nacos → usql 连接 → schema/表归属核对，再通过 `usql` 执行下列单条查询。SQL 方言以实际连接类型为准。

### Step 1：解析采集任务 ID
- 若给的是采集任务名/id：
  ```sql
  SELECT CAST(gc.rec_id AS CHAR) AS gather_id, gc.gather_name,
         CAST(gc.system_id AS CHAR) AS system_id, gc.start_time,
         CAST(ds.scene_id AS CHAR) AS scenario_id, ds.system_name, sc.name AS scene_name
  FROM gwb_gather_config gc
  LEFT JOIN gwb_docking_system ds ON ds.rec_id = gc.system_id
  LEFT JOIN gwb_scene sc ON sc.rec_id = ds.scene_id
  WHERE gc.gather_name LIKE '%<名称>%'   -- 或 gc.rec_id = <id>
  ```
  模糊匹配返回多条 → 列出（gather_id / gather_name / system_name）让用户选。
- 若给的是场景名/id：
  ```sql
  SELECT CAST(sc.rec_id AS CHAR) AS scenario_id, sc.name AS scene_name,
         CAST(ds.rec_id AS CHAR) AS system_id, ds.system_name,
         CAST(gc.rec_id AS CHAR) AS gather_id, gc.gather_name
  FROM gwb_scene sc
  LEFT JOIN gwb_docking_system ds ON ds.scene_id = sc.rec_id
  LEFT JOIN gwb_gather_config gc ON gc.system_id = ds.rec_id
  WHERE sc.name LIKE '%<名称>%'   -- 或 sc.rec_id = <id>
  ```
  列出该场景下所有采集任务，让用户选要清理哪个。

> ⚠️ 上面用 `CAST(... AS CHAR)` 是为了拿到雪花 id 的字符串真值（避免 JS 精度丢失）。后续所有 SQL 的 id 条件都用这里的字符串真值。

解析完成后，**展示解析结果**（gather_id / system_id / scenario_id / gather_name / system_name / scene_name / start_time）供用户核对；只有多条候选或目标不一致时才询问，唯一明确的结果继续后续步骤。

### Step 2：探测实际有数据的月份（用逻辑表 GROUP BY）
直接查逻辑表，按月聚合，确认该任务在哪些月份有数据：
```sql
SELECT DATE_FORMAT(transaction_date,'%Y%m') AS ym, COUNT(*) AS cnt,
       MIN(transaction_date) AS min_d, MAX(transaction_date) AS max_d
FROM gwb_original_index
WHERE scenario_id = :SCENE_ID AND system_id = :SYSTEM_ID
  AND gather_id = :GATHER_ID
  AND transaction_date >= DATE ':DATE_FROM'
  AND transaction_date <  DATE ':DATE_TO'
GROUP BY DATE_FORMAT(transaction_date,'%Y%m')
ORDER BY ym;
```
- `cnt=0`（无任何行）→ 该范围无数据，提示用户确认范围/任务是否正确，不生成删除。
- 展示各月行数供用户核对；范围明确且已有执行授权时继续，不重复索取同一授权。

> 删除时不需要逐月拆分——TDSQL 代理按 `transaction_date` 范围自动路由到所有相关分片，一条带范围条件的 DELETE 即可覆盖整个日期范围。GROUP BY 月份仅用于让用户核对数据分布。

### Step 3：确定执行模式
用户已明确要求执行时，在授权范围内继续预检；仅要求脚本或未明确执行时只生成 SQL，不重复询问模式。

生成或执行前必须核对任务过滤、共享引用、重置范围和事务限制，先读 [详细流程](references/cleanup.md)。

使用 Skill 目录下的 `scripts/generate_cleanup.py`，传入已确认的 `--gather-id`、`--scene-id`、`--system-id`、`--date-from`、`--date-to`（ISO 日期，左闭右开）。默认仅输出各表 COUNT。交付完整脚本时传 `--include-delete`，保留采集日志时传 `--keep-log`。脚本只写标准输出，不连接数据库。先单独核对预检结果，禁止把完整输出直接管道到数据库。断点表重置覆盖整个任务和系统，与日期无关。

### Step 4b：执行前预检
1. 对每个有数据的月份、每个待删表，先 `SELECT COUNT(*)` 展示待删行数。
2. 任一行数异常（为 0 或异常大）→ 停下让用户复核。
3. 用户明确要求执行后，按 `bs-database-query` 核对事务范围，通过标准输入在单次 usql 事务中执行；不要使用 `-1 -f`，也不要拆成逐条自动提交。执行后核对实际清理和重置结果。
4. 按公共 Skill 在语句后输出带步骤标签的 `ROW_COUNT`，整体事务成功后报告各条已提交的影响行数；失败回滚不能报告为删除成功。

## 安全护栏（始终生效）

- 任何 DELETE 执行前，必须先展示解析出的 ID + 各表预检行数。
- 实际 DELETE 必须有用户明确执行授权；复用当前任务已给授权，目标或范围发生变化时重新核对。
- 每个 DELETE 直接限定目标任务范围，或通过已核对的任务索引集合定位。会话和批次还需排除共享引用，不能仅按场景、系统和日期扩大删除范围。
- 生成脚本模式仅交付 SQL，按当前工作区 `AGENTS.md` 放在工作区根目录的 `.mixed/deliverables/<任务目录>/`，聚合工作区使用聚合根目录并复用已有任务目录。
- 明确标注 `index` 用 `scenario_id`、`data` 用 `scene_id`。

## Notes / 注意事项

1. **目标库**：以公共查询 Skill 核对的环境、usql 连接名和 schema 为准，不使用历史别名推断。
2. **不备份**：本 skill 不做备份，由用户在客户端自行备份后再执行。
3. **不触发采集**：本 skill 只清场 + 重置进度，实际重采由用户/调度触发。
4. **兄弟 skill 区别**：`bs-gateway-scene-sql-generator` 只注册场景（gwb_scene 等 INSERT），不删数据；本 skill 只删数据 + 重置进度。
5. **分表后缀**：`_YYYYMM`，分片键 `transaction_date`，由 ShardingSphere `DateShardingAlgorithm`（pattern `yyyyMM`）生成。
