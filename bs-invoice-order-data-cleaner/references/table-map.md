# 表清单（2026-12 在 dev 环境对 15061124/0000049268 实测）

月份后缀 `_202612` 按业务月份替换。执行顺序：明细/日志 → 主表 → 对账。

## 综合库 zhsfcs
| 类别 | 表 | 关联 |
|---|---|---|
| 开票 | zhsf_inv_record_YYYYMM / zhsf_inv_record_item_YYYYMM(pid=主表 rec_id) / zhsf_business_vouchers_YYYYMM | bill_no, bill_batch_code |
| 开票日志 | zhe_voucher_log_YYYYMM / zhe_voucher_item_log_YYYYMM(pid) / zhe_trans_item_log_YYYYMM | bill_no, business_no |
| 用户凭证 | zhsf_user_ele_voucher_0..99 | bill_no, bill_batch_code(分片，需扫 100 张) |
| 待开/申请 | zhsf_wait_inv_YYYYMM, zhsf_wait_inv_item_YYYYMM, zhsf_inv_apply_YYYYMM, zhsf_inv_apply_item_YYYYMM | business_no=订单号 |
| 订单/单据 | zhsf_business_document_YYYYMM, zhe_document_channel_YYYYMM, zhe_document_opt_log_YYYYMM | business_no |
| 交易 | zhsf_transaction_bill_YYYYMM, zhe_transaction_channel_YYYYMM(ori_business_no), zhe_transaction_log_YYYYMM, zhe_bus_trans_rel_YYYYMM | business_no |
| 支付订单 | jhzf_transaction_order_YYYYMM, jhzf_pay_transaction_YYYYMM | mch_order_no=订单号 |
| 日志/通知 | zhe_operation_log_YYYYMM, zhe_subscribe_notif_YYYYMM, zhsf_subscribe_doing | business_no |
| 对账 | zhe_bill_recon_detail(business_no, bill_no, record_id), zhe_bill_recon_record(rec_id=record_id) | |

## 行业库 saas_04
| 类别 | 表 | 关联 |
|---|---|---|
| 开票 | une_ebill(fbillno,fbillbatchcode) / une_ebill_item(fpid=une_ebill.fid) / une_ebill_business_index / une_ebill_billno_index(号段) | |
| 其他 | bill_safe_fin_bill, ibe_bill_accounting_detail(rec_id 主键) | fbillno, fbillbatchcode |
| 通知 | ibe_bill_notice_detail, ibe_bill_notice_channel, ibe_bill_notice_channel_record | fbillno, fbillbatchcode |
| 对账 | ube_central_check_item_fail, ube_central_check_item(bill_no,bus_no,pid), ube_central_check_sum, ube_central_check(头, fid=item.pid) | |

## 已核对为 0 行、无需删除
une_ebill_attachment / _attachment_set / _attachment_push_todo / une_ebill_unique_element_item / une_ebill_replace；
综合库 ice_order_*、ibe_order_info_* 按订单号不命中。

## 未自动处理
- ube_central_check_sum 汇总行与 item 无直接外键，按 fdate+agen_id_code+total_num/current_num 人工核对。
- 同日无关联明细的 ube_central_check 头记录归属需确认。
