---
name: bs-menu-create
description: 根据用户指定的名称、父菜单、应用模板和权限范围，为 BS 运营平台新增菜单或按钮生成 SQL。适用于新增菜单、挂载子菜单和创建菜单脚本；导出已有菜单使用 bs-menu-export，单纯提到表名或菜单 code 不触发创建。
---

# 菜单导入脚本生成

## 这个技能在干什么

运营平台数据库是 SaaS 权限菜单的源头模板。新菜单由 5~6 张 `auth_temp_*` 表协作描述：功能模板、应用归属、模板与功能关系、菜单、按钮权限、角色绑定。本技能根据用户的菜单描述，自动**查询同级现状**、**生成全链路 INSERT SQL**，避免人工硬编码 ID 与字段。

最后会生成一份纯 SQL 脚本交给用户，由用户自己粘贴到数据库客户端执行（可能加事务）。**不自动执行写入**，因为运营平台是共享库，写错代价大。

## 数据库连接与查询入口

实际查库统一使用 `bs-database-query` Skill 的环境定位和 `usql` 流程。用户未指定连接名时先核对运行环境与 Nacos 数据源，不根据“运营平台”或历史别名猜库。确认当前 schema 与 `auth_temp_*` 表归属后复用该连接。

下列代码块是 SQL 模板；按目标数据库填写并正确转义参数后，每条查询单独执行：

```bash
usql -X -w -q -J -v ON_ERROR_STOP=1 '<已核对连接名>' -f '<单条查询.sql的绝对路径>'
```

以下 SQL 展示业务关系；执行前展开 `SELECT *` 的实际列，将要复用的主键和外键列显式转为字符串。为便于分别解析 JSON，多个 SELECT 示例分别调用；执行前在 SQL 中按目标方言添加合理行数限制。

雪花 ID 查询为字符串，避免 JSON 数字经 JavaScript 解析后失真。MySQL 使用 `CAST(rec_id AS CHAR)`；其他方言遵循公共查询 Skill。凭据使用 usql 原生私有配置（权限 0600）；不输出配置内容，不把带凭据的连接串放入命令行。

## 工作流程

### Step 0：先用 usql 探查，避免重复插入

任何新增请求进来，第一件事是查目标 code / 名字是否已存在。**重复就停止**。

```sql
SELECT rec_id, name, code, function_code, parent_id, rec_created_time
FROM auth_temp_function
WHERE code = '<目标code>' OR name = '<目标名称>';
```

（连接名以公共查询 Skill 核对结果为准，不自动新建或切换连接。）

#### 如果 0 行
继续后续步骤。

#### 如果 ≥ 1 行：必须停止，但**别把诊断塞进 SQL 文件**

错误做法（曾经踩过的）：把所有诊断信息当注释塞进 `<菜单名>_菜单脚本.sql`，文件名误导用户以为有 SQL 可执行，但里面其实全是注释。

正确做法：

1. **不生成 SQL 文件**（任何 .sql 文件都不要写）
2. **生成单独的报告文件**：`<菜单名>_DUPLICATE_REPORT.md`
3. 报告内容包括：
   - 已存在记录的 rec_id、name、code、function_code、parent_id、rec_created_time
   - 已挂载的模板（auth_temp_application_function）
   - 已绑定的角色（auth_temp_group_permission）
   - 父菜单的实际位置（确认是不是用户期望的）
4. 说明具体冲突并询问希望复用还是修改已有菜单；不默认删除重建。用户已有明确处理要求时按其范围继续。

### Step 1：理解菜单类型与必生成的表

| 类型 | 特征 | 例子 |
|------|------|------|
| `category`（分类菜单） | 像文件夹，无 code，category=1, leaf=0 | "对账管理"、"差异管理" |
| `function`（叶子功能） | 有 code，category=0, leaf=1 | "差异数据自动核销" |
| `function_item`（按钮权限） | 挂在叶子功能下的按钮 | "新增"、"删除"、"导出" |

如果用户没明说，**根据是否提供 code 推断**：有 code → function；没 code 且名字像文件夹 → category；同时还提供按钮列表 → function + 多个 function_item。

#### 每种类型必须生成的表（关键！容易漏 permission）

| 表 | 叶子菜单 (function) | 分类菜单 (category) |
|----|--------------------|---------------------|
| auth_temp_function | ✅ 必须 | ✅ 必须 |
| auth_temp_function_product | 按产品归属核对后决定 | 按产品归属核对后决定 |
| auth_temp_application_function | ✅ 必须（每个模板一条）| ✅ 必须（每个模板一条）|
| **auth_temp_permission** | **✅ 必须（每个模板一条）** | **✅ 必须（每个模板一条）⚠️ 极易漏！** |
| auth_temp_function_item | 按目标功能项生成或复用 | ❌ 不生成 |
| auth_temp_permission_item | 有功能项且需要菜单权限映射时按模板挂载 | ❌ 不生成 |
| auth_temp_group_permission | 仅在用户明确授权角色范围时生成 | 仅在用户明确授权角色范围时生成 |

菜单相关范围必须拆成四项核对，不能相互推断：

1. **产品归属**：查 `auth_temp_function_product`，确认功能是否归属产品。
2. **产品包绑定**：另查 `oper_res_product_function` 与 `oper_res_product_function_item`，确认运营库中实际在用的产品包编码、ID，以及功能和功能项分别绑定关系。先核对目标库表结构和关联键。多个模板共用同一产品包时，按实际关联键对每个功能和功能项只建立所需的一条关系，不按模板重复造关系。
3. **模板挂载**：查 `auth_temp_application_function` 与 `auth_temp_permission`，逐模板核对挂载和菜单层级。
4. **角色授权**：仅按用户明确给出的授权范围处理 `auth_temp_group_permission`。叶子菜单也不例外，未指定角色时不自动绑定；如既有需求材料写着“叶子必绑角色”，应将其视作待确认的授权范围，不据此擅自扩大授权。

产品归属不代表已绑定具体产品包，模板挂载也不代表已有产品包入口。导出或编写迁移时分别列出产品、产品包、模板和角色结果。

产品包查询先通过目标库元数据确认字段，再按已核对的关系键查询。常见结构中 `oper_res_product.rec_id` 是产品 ID，`product_code` 是产品包编码；`oper_res_product_function` 以 `product_id + function_id` 关联功能，`oper_res_product_function_item` 以 `product_id + function_id + function_item_id` 关联功能项。状态字段及“在用”取值须按目标库字典或实际数据解释，不硬编码猜测。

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

不同目标库若列名、方言或关联键不同，先按元数据与样例记录调整查询。核对是否已有绑定时使用已确认的业务关系键，不以关系行 `rec_id` 单独判断。

### 新建、移动与增加模板入口

- **新建功能**：仅在目标功能确实不存在时创建功能和所需关系。
- **同模板移动已有菜单**：复用原 `auth_temp_function`、`auth_temp_permission` 的 ID 及既有权限关联，只更新经核对需要变化的位置字段。迁移中不得删除重建菜单或更换 ID。
- **给其他模板增加入口**：复用已有功能及功能项，在目标模板分别新建 `auth_temp_application_function`、`auth_temp_permission` 和所需 `auth_temp_permission_item`，沿目标模板现有父级与字段规则挂载。全局功能及功能项和产品包关系仅在缺失时补齐，不因多模板重复插入。
- **已有迁移已归档**：不得改写已发布迁移。新增后续迁移，明确依赖已有功能 ID，并核对迁移执行顺序及目标库现状。

**为什么分类菜单也要 permission**：前端菜单树是从 `auth_temp_permission` 渲染的，而不是 `auth_temp_function`。如果只插 function 不插 permission，菜单树会断层——用户在前端看不到这个分类节点，子菜单也"挂不上"。`auth_temp_function` 是模板抽象层，`auth_temp_permission` 才是真实渲染层。**写脚本时必须显式问自己：分类菜单的 permission 行写了吗？**

### Step 2：用 usql 探查参照功能

参照功能用来"克隆"出新菜单的 product、permission、group_permission 字段，避免漏字段或瞎猜。

**参照功能选择策略**：
- 优先：用户指定的兄弟菜单（最稳）
- 次选：父菜单（适用于按层级新增，但权限/产品归属可能不直接适用）

```sql
-- 查参照功能（按 name 精确再模糊）
SELECT * FROM auth_temp_function WHERE name = '差异数据手动处理' LIMIT 1;

-- 拉取它的 5 表关联数据
SELECT * FROM auth_temp_function_product WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_application_function WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_permission WHERE function_id = <参照ID>;
SELECT * FROM auth_temp_group_permission WHERE permission_id IN (SELECT rec_id FROM auth_temp_permission WHERE function_id = <参照ID>);
```

读字段时注意：

- `bit(1)` 类型用 `field+0 as field` 转成 0/1 阅读，写回时用 `b'0'` / `b'1'`
- 通过 usql 的已核对连接查询；用中文结果验证字符编码，不能直接照搬旧客户端的连接参数。
- usql 使用 `-J` 输出 JSON；读取 bit 字段时可加 `+0` 转数字。

### Step 3：决定父级与同级排序

这一步**不能拍脑袋**，必须查实际数据。曾经踩过的坑：参照功能选了父级，结果新菜单 parent_id 指向了父级而不是父级再上一层；或者 display_sort 写 1，结果与同级 2045/2046/2047 完全脱节。

**parent_id 的判定**：

- 用户要求“挂在 Y 下”：父功能为 Y 的 `rec_id`。
- 用户要求“与 Y 同级”：父功能为 Y 的 `parent_id`，不因 Y 或新菜单是分类节点而改为子级。
- 参照菜单只提供字段风格，不能替代用户指定的层级关系。每个应用模板的父 permission 必须分别查出，不能把 function ID 当成 permission ID。

**display_sort 的判定**：仅当用户要求末尾追加时，才使用同级最大值加一。

```sql
-- function 表
SELECT COALESCE(MAX(display_sort), 0) + 1 FROM auth_temp_function
WHERE parent_id = <目标父级>;

-- permission 表（按每个 app_id 分别计算）
SELECT COALESCE(MAX(display_sort), 0) + 1 FROM auth_temp_permission
WHERE parent_id = <permission父级> AND app_id = <目标app_id>;
```

用户要求插入现有菜单之间时，不用 `MAX+1`。查询目标模板的同级菜单和实际排序字段，核对重复排序值、列精度/取值范围及页面实际排序规则，再按该规则确定新值。若产品表记录顺序与截图不同，先确认采用哪项作为验收依据。模板版本仅对实际受影响且按发布约定需同步的模板递增；全局功能版本仅在全局功能/功能项变化按约定需要发布时递增。同一批全局功能版本最多递增一次。产品包关系变化本身不自动推出模板版本或全局功能版本都要递增。

### Step 4：生成并核对主键

沿用当前项目已有 ID 生成机制，保持大整数精度；没有可用生成方式时保留待补主键占位符并说明，不用随机数或“时间戳加序号”冒充雪花算法。每条记录主键独立，关系外键复用相应主键。

生成后检查目标字段范围、本批唯一性以及对应表中候选 ID 是否占用。查询未占用不构成并发锁定，执行前仍需核对冲突，不能声称时间戳天然保证不重复。

### Step 5：function_code 取下一个可用编号

⚠️ **这一步最容易错**：之前实测多次出现取 F2109 而真实库里 max 已经到 F3670+，导致主键冲突或唯一索引冲突。

`function_code` 是**全表唯一序号**，**不是**同 parent / 同 app_id 内唯一。所以 `SELECT MAX` 时**不能加任何 WHERE**（除了过滤格式）：

```sql
-- 必须通过 usql 执行查询，以实际结果为准
SELECT CAST(COALESCE(MAX(CAST(SUBSTRING(function_code, 2) AS UNSIGNED)), 0) AS CHAR) AS max_fcode_number
FROM auth_temp_function
WHERE function_code REGEXP '^F[0-9]+$';
```

读取整数最大值后加一，用至少四位十进制格式补零并加 `F`：例如 3670 → F3671，9999 → F10000；超过四位时不能截断。再核对本任务待执行脚本中的预留编号并跳过占用值。

**绝对不要**：

- ❌ 凭印象写 `F2109` 之类的小值
- ❌ 加 `WHERE parent_id = X` 限制扫描范围
- ❌ 用 `LIKE 'F0%'` 这种只看 F0 开头的过滤
- ❌ 不查直接写一个看起来"小一点没用过的"

**写脚本前必须确认**：你刚才执行 usql 取出的 max 是多少？记下来，新 function_code 是 max+1。如果你不确定 max 的实际值，重跑一次 SELECT。

编号按数值递增，显示宽度至少四位；不能固定使用会截断长字符串的四位 LPAD。

### Step 6：生成最终脚本（纯 SQL）

输出路径遵循当前工作区 `AGENTS.md`，使用工作区根目录的 `.mixed/deliverables/<任务目录>/{菜单名称}_菜单脚本.sql`。聚合工作区使用聚合根目录，并复用已有任务目录。

模板见 [references/script_template.md](references/script_template.md)。关键点：

1. **字节字段** 用 `b'0'` / `b'1'`（不是 0/1 也不是 false/true）
2. **NULL 字段** 显式写 `NULL`，不省略
3. **不要包 Groovy `notExist()` / `executeMultiCommand`**，除非用户明确说要 Flyway 风格
4. **顺序很重要**：`auth_temp_function` → `auth_temp_function_item`（如有）→ `auth_temp_function_product`（按产品归属需要时）→ `oper_res_product_function` / `oper_res_product_function_item`（按产品包绑定需要时）→ `auth_temp_application_function` → `auth_temp_permission` → `auth_temp_permission_item` → `auth_temp_group_permission`（仅明确授权时）→ 经判定需要的版本更新
5. 模板版本与全局功能版本分别判断是否需要更新；按变更类型和同类迁移确认，避免由产品包关系变化自动推导两者都递增。

```sql
UPDATE auth_temp_application SET template_version = template_version + 0.01 WHERE rec_id = <app_id>;
UPDATE auth_temp_function_version SET template_version = template_version + 0.01;
```

若经同类迁移核对确认需要递增模板版本，则每个受影响 app_id 更新一次；全局功能版本只有在全局功能/功能项变更按发布约定需要更新时递增一次。

### Step 7：交付与提示

把 SQL 文件路径告诉用户，并提醒：

- 这是**非幂等**脚本，重复执行会主键冲突
- 建议手工外包 `START TRANSACTION; ... COMMIT;`
- 如需执行，由公共查询 Skill 重新核对目标连接、schema 和写入范围。

## 常见请求模式与处理

| 用户说 | 你应该 |
|--------|--------|
| "新增 X 菜单，挂在 Y 下面" | 按用户描述确认分类/叶子/按钮类型。查询 Y 的真实位置；只询问仍缺少的 code、模板与权限范围 |
| "导入菜单 reconciliation:diff:auto:writeoff" | 提取 code，反向问名字与父菜单 |
| "和差异数据手动处理同级，加个自动核销" | 参照功能 = "差异数据手动处理"（兄弟）；新菜单 parent = 参照的 parent_id |
| 用户给了一堆按钮："新增、删除、详情、编辑" | 生成 N 条 function_item + N 条 permission_item |
| "对账平台下加个分类叫 XX" | type=category，code 留空，category=1, leaf=0 |

## 字段默认值参考

详见 [references/field_defaults.md](references/field_defaults.md)。核心字段速查：

| 表 | 字段 | function 默认 | category 默认 |
|----|------|---------------|---------------|
| function | enabled | b'1' | b'1' |
| function | category | b'0' | b'1' |
| function | leaf | b'1' | b'0' |
| function | url / mobile_url / applicable_version | '' | '' |
| permission | internal | b'1'（克隆参照）| b'1' |
| permission | open_mode | 0 | 0 |
| permission | applied_range | '0' | '0' |

## 角色绑定 (group_permission)

默认逻辑：

- 用户指定角色时按模板核对；明确要求与参照菜单相同时才复用角色绑定。未明确授权范围时先列出参照建议并询问，不自动绑定单位管理员。
- 单位管理员的 group_id 通过 `app_id` 反查：

```sql
SELECT rec_id FROM auth_temp_group WHERE app_id = <模板app_id> AND code = '001';
```

- 如果用户说"和参照菜单一样"，则克隆参照菜单 permission 下所有 group_permission 行

## 多模板支持

新菜单常常要同步到多个应用模板（KSYTCommon / PT0001 / PT0081 / CSYTHCommon）。每个目标模板分别处理：

- 一条 `auth_temp_application_function`
- 一条 `auth_temp_permission`（parent_id 在每个模板下不同，要分别查）
- 仅在用户明确授权时建立所需 `auth_temp_group_permission`
- 按变更影响和发布约定判断是否更新该模板版本

`auth_temp_function` 和 `auth_temp_function_product` 全局只一条。产品包关系也按实际产品包及其业务关联键核对，不按模板数重复插入。全局功能版本是否更新按本次全局功能/功能项变化及同类迁移约定单独判断。

以下仅示例查询模板候选；用户未指定且不能从上下文唯一确定时询问，不默认写入全部模板：

```sql
SELECT rec_id, name, code FROM auth_temp_application
WHERE code IN ('KSYTCommon','PT0001','PT0081','CSYTHCommon');
```

## 必查清单（按顺序）

执行前依次确认：

1. ✅ 已用 usql 查过目标 code；已判定是新建、同模板移动、还是为其他模板增加入口；若冲突已生成 DUPLICATE_REPORT.md（不是 SQL 文件）
2. ✅ 已查参照功能及适用的产品归属、产品包、模板、菜单、功能项和角色关系，且按四项范围分别核对
3. ✅ parent_id 符合用户要求的“子级/同级”关系，各模板父 permission 已核对
4. ✅ 排序按末尾追加或指定插入分别核对；插入已检查并列、字段精度和页面排序规则
5. ✅ function_code 取的是 F + (max+1) padded，**SELECT MAX 时未加 WHERE 限制**
6. ✅ 主键来自项目 ID 机制，类型与占用情况已核对
7. ✅ bit 字段用 `b'0'/b'1'`，NULL 显式写
8. ✅ **分类菜单也写了 auth_temp_permission 行**（最容易漏！）
9. ✅ 产品归属、产品包绑定、模板挂载、角色授权分别核实；版本递增已按同类迁移确认并去重
10. ✅ 已告诉用户脚本路径，不擅自执行写入

回归核对可使用湖南职防“对账执行日志”案例：覆盖四个模板和三个实际产品包，其中两个模板共用同一个包；确认移动时保留旧菜单 ID，目标菜单顺序符合已确认依据，功能项关系正确，并按同类迁移验证模板/全局功能版本递增。产品包、模板和角色关联分别验收。

## 失败案例（务必避免）

参考 [references/lessons.md](references/lessons.md)，记录了真实踩过的坑（parent_id 错位 5158... vs 5745...、display_sort=1 而非 2048、硬编码 ID 撞 max 等）。
