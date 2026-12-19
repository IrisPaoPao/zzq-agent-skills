---
name: bs-invoice-order-data-cleaner
description: 综合收费(zhsfcs)与非税行业(saas_04)按票号/订单号清理开票数据和订单数据的技能。给票号+批次代码(+订单号)，自动定位两个库里实际命中的表和主键，生成逐表 DELETE 审阅稿(只读)，用户确认后在各库事务内执行并复查为 0，用于重开票、重对账前清理。触发场景：用户说"删这张票""清理票据数据""删开票数据和订单""重开票前清数据""对账失败要重来"，或提到 une_ebill / zhsf_inv_record / zhe_bill_recon / jhzf_transaction_order 等表的单票清理。区别于 bs-reconciliation-data-cleaner(按对账主题清 rec_* 表)和 bs-gateway-dirty-data-cleaner(清网关采集数据)。
---

# 单票开票与订单数据清理

针对**一张票据 + 其对应订单**，清理综合库 `zhsfcs` 与行业库 `saas_04` 中的开票、订单、对账数据。这是**硬删除**，必须先审阅再执行。

## 前置
1. 连接定位遵循 `bs-database-query`：确认环境后核对 usql 别名(本机 dev 示例：综合 `dev_zhsfcs_mysql`，行业 `dev_tdsql_saas02`)，不得猜库。换环境重新核对。
2. 向用户确认：票号、批次代码、订单号(没有就先按票号在综合库 `zhsf_inv_record_YYYYMM` 查出 `business_no`)、业务月份、**清理范围**(只删开票 / 开票+订单 / 同时清对账)。同批次其他票不能动。

## 流程
1. **定位(只读)**：运行 `scripts/gen_delete_sql.py`，输出 `zh_del.sql` / `hy_del.sql`，脚本不执行任何 DELETE。
   ```bash
   python3 scripts/gen_delete_sql.py --bill-no <票号> --batch-code <批次> --order-no <订单号> \
     --month <yyyyMM> --zh-conn <综合别名> --hy-conn <行业别名> --out <工作区>/.mixed/temp/<日期>/
   ```
2. **补缺**：脚本对 `ube_central_check`(头)/`ube_central_check_sum`(汇总)、`une_ebill_billno_index`(号段) 只给人工核对提示，按 `references/` 逐项确认后补 DELETE。对照 `references/table-map.md` 检查是否漏表，并把整份 SQL 交用户审阅。
3. **执行(用户明确确认后)**：每个库一个事务，从标准输入执行，禁止 `-f`：
   ```bash
   usql -X -w -q -v ON_ERROR_STOP=1 -1 <别名> < zh_del.sql
   ```
   每条 DELETE 后有 `\echo n :ROW_COUNT`，核对每条影响行数与预期一致(通常 1)。
4. **复查**：按票号和订单号对 `references/table-map.md` 所有表重新计数，全部应为 0。
5. 汇报：删除的表、行数、保留项。用户若在页面重新对账，会生成新的对账明细，需再清一次。

## 铁律
- 按月分表(`_YYYYMM`)必须一起处理，不能只扫无后缀表；综合库用户凭证表是 `zhsf_user_ele_voucher_0~99` 分片表。
- 19 位 ID 一律按字符串比较和拼 SQL(`fid='...'`)，数字比较会精度丢失并误匹配多行。
- DELETE 条件用主键，不能只用票号；每条删除前预期命中行数先核实。
- `une_ebill_billno_index` 是号段，只有 `fbgnBillNo=fendBillNo=本票号` 时才能删。
- 查询 `select *` 遇零日期会报 Scan 错误，改为显式列并把日期 `cast(... as char)`。
- 变更前后的 SQL 放 `.mixed/temp/yyyy-MM-dd/`，不写凭据。
