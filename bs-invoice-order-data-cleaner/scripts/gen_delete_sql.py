#!/usr/bin/env python3
"""按票号/订单号生成 综合库(zhsfcs)+行业库(saas_04) 的逐表 DELETE 审阅稿。只读查询，不执行 DELETE。
用法: gen_delete_sql.py --bill-no 0000049268 --batch-code 15061124 --order-no 20261219786595840 \
        --month 202612 --zh-conn dev_zhsfcs_mysql --hy-conn dev_tdsql_saas02 --out DIR
连接别名必须先按 bs-database-query 核对；--order-no 可省(只清票)，--bill-no 可省(只清订单)。
"""
import argparse, json, os, subprocess

def run(conn, sql):
    r = subprocess.run(['usql','-X','-w','-q','-J',conn,'-c',sql],capture_output=True,text=True,timeout=280)
    o = r.stdout
    if '[' not in o: raise SystemExit(f'查询失败 {conn}: {r.stderr or o}\n{sql}')
    return json.loads(o[o.index('['):])

def pk(conn, schema, t):
    rows = run(conn, f"select column_name c from information_schema.statistics where table_schema='{schema}' and table_name='{t}' and index_name='PRIMARY' order by seq_in_index")
    return [r['c'] if 'c' in r else r['C'] for r in rows]

def collect(conn, schema, t, where, tag):
    """返回 (delete语句列表, 命中行[pk字典])。主键值一律 cast 成字符串，避免 19 位 ID 精度丢失。"""
    keys = pk(conn, schema, t)
    if not keys: return [f'-- {t}: 无主键，需人工处理'], []
    sel = ', '.join(f"cast({k} as char) {k}" for k in keys)
    rows = run(conn, f"select {sel} from {schema}.{t} where {where}")
    out = []
    for r in rows:
        w = ' AND '.join(f"{k}='{r[k]}'" for k in keys)
        out.append(f"DELETE FROM {schema}.{t} WHERE {w};")
    return out, rows

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--bill-no'); a.add_argument('--batch-code'); a.add_argument('--order-no')
    a.add_argument('--month', required=True, help='分表月份 yyyyMM，取开票/业务日期所在月')
    a.add_argument('--zh-conn', required=True); a.add_argument('--hy-conn', required=True)
    a.add_argument('--out', required=True)
    g = a.parse_args(); m = g.month
    os.makedirs(g.out, exist_ok=True)
    B, C, O = g.bill_no, g.batch_code, g.order_no

    # ---------- 综合库 zhsfcs ----------
    zh = []; hits = {}
    def z(t, where, label=None):
        s, rows = collect(g.zh_conn, 'zhsfcs', t, where, t); zh.extend(s); hits[t] = len(rows); return rows
    if B:
        inv = z(f'zhsf_inv_record_{m}', f"bill_no='{B}'" + (f" and bill_batch_code='{C}'" if C else ''))
        for r in inv: z(f'zhsf_inv_record_item_{m}', f"pid='{r['rec_id']}'")
        z(f'zhsf_business_vouchers_{m}', f"bill_no='{B}'")
        vl = z(f'zhe_voucher_log_{m}', f"bill_no='{B}'")
        for r in vl: z(f'zhe_voucher_item_log_{m}', f"pid='{r['rec_id']}'")
        z(f'zhe_trans_item_log_{m}', f"bill_no='{B}'")
        for i in range(100): z(f'zhsf_user_ele_voucher_{i}', f"bill_no='{B}'")
        z('zhe_bill_recon_detail', f"bill_no='{B}'")
    if O:
        for t, c in [('zhsf_wait_inv_item','business_no'),('zhsf_wait_inv','business_no'),('zhsf_inv_apply_item','business_no'),('zhsf_inv_apply','business_no'),
                     ('zhsf_business_document','business_no'),('zhe_document_channel','business_no'),('zhe_document_opt_log','business_no'),
                     ('zhsf_transaction_bill','business_no'),('zhe_transaction_channel','ori_business_no'),('zhe_transaction_log','business_no'),('zhe_bus_trans_rel','business_no'),
                     ('jhzf_transaction_order','mch_order_no'),('jhzf_pay_transaction','mch_order_no'),
                     ('zhe_operation_log','business_no'),('zhe_subscribe_notif','business_no'),('zhe_trans_item_log','business_no')]:
            z(f'{t}_{m}', f"{c}='{O}'")
        z('zhsf_subscribe_doing', f"business_no='{O}'"); z('zhe_bill_recon_detail', f"business_no='{O}'")
    # 对账头记录：由已命中的对账明细 record_id 反查
    rec = []
    for w in ([f"bill_no='{B}'"] if B else []) + ([f"business_no='{O}'"] if O else []):
        rec += run(g.zh_conn, f"select distinct cast(record_id as char) r from zhsfcs.zhe_bill_recon_detail where {w}")
    for r in {x['r'] for x in rec}: zh.append(f"DELETE FROM zhsfcs.zhe_bill_recon_record WHERE rec_id='{r}';  -- 注意：删前确认该头记录下没有其他票的明细")

    # ---------- 行业库 saas_04 ----------
    hy = []
    if B:
        cond = f"fbillno='{B}'" + (f" and fbillbatchcode='{C}'" if C else '')
        eb, rows = collect(g.hy_conn, 'saas_04', 'une_ebill', cond, ''); fids = [r['fid'] for r in rows]
        for f in fids:
            s, _ = collect(g.hy_conn, 'saas_04', 'une_ebill_item', f"fpid='{f}'", ''); hy += s
        hy += eb
        for t in ['une_ebill_business_index','bill_safe_fin_bill','ibe_bill_accounting_detail','ibe_bill_notice_detail','ibe_bill_notice_channel','ibe_bill_notice_channel_record']:
            s, _ = collect(g.hy_conn, 'saas_04', t, cond, ''); hy += s
        if C:
            s, rows = collect(g.hy_conn, 'saas_04', 'une_ebill_billno_index', f"fbillBatchCode='{C}' and '{B}' between fbgnBillNo and fendBillNo", '')
            hy += s
            hy.append('-- 注意: une_ebill_billno_index 是号段，上面命中行的 fbgnBillNo/fendBillNo 必须只覆盖这一张票才能删，否则人工处理')
        for t in ['ube_central_check_item_fail','ube_central_check_item']:
            s, rows = collect(g.hy_conn, 'saas_04', t, f"bill_no='{B}'", ''); hy += s
        hy.append("-- ube_central_check(头) / ube_central_check_sum(汇总): 用 item 的 pid 定位头，汇总按同 fdate+agen_id_code 且 total_num=1 的行人工核对后再补 DELETE")
        hy.append("-- 先执行: select * from saas_04.ube_central_check where fid in (上面 item 的 pid);")
    zh = list(dict.fromkeys(zh)); hy = list(dict.fromkeys(hy))  # 去重(同一行可能被票号和订单号同时命中)
    open(os.path.join(g.out,'zh_del.sql'),'w').write('\n'.join(f"{s}\n\\echo {i} :ROW_COUNT" if s.startswith('DELETE') else s for i,s in enumerate(zh,1))+'\n')
    open(os.path.join(g.out,'hy_del.sql'),'w').write('\n'.join(f"{s}\n\\echo {i} :ROW_COUNT" if s.startswith('DELETE') else s for i,s in enumerate(hy,1))+'\n')
    print('综合库命中表:', {k:v for k,v in hits.items() if v})
    print(f"已生成 {g.out}/zh_del.sql ({sum(s.startswith('DELETE') for s in zh)} 条), hy_del.sql ({sum(s.startswith('DELETE') for s in hy)} 条)。未执行任何 DELETE。")

if __name__ == '__main__': main()
