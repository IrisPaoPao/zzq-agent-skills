"""从已测试的逻辑表模板生成预检或清理 SQL，无数据库连接。"""
import argparse
from datetime import date
from pathlib import Path
import re

TEMPLATE = Path(__file__).resolve().parents[1] / 'references/cleanup.md'
TABLES = ['gwb_original_item', 'gwb_data_source_session', 'gwb_data_source_batch',
          'gwb_original_data', 'gwb_original_index', 'gwb_gather_page_record', 'gwb_gather_log']


def generate(gather_id, scene_id, system_id, date_from, date_to, include_delete=False, keep_log=False):
    ids = dict(GATHER_ID=gather_id, SCENE_ID=scene_id, SYSTEM_ID=system_id)
    if any(not re.fullmatch(r'[1-9][0-9]{0,18}', v) or int(v) > 2**63 - 1 for v in ids.values()):
        raise ValueError('ID 必须是正整数，且不能超过有符号 BIGINT 范围')
    dates = dict(DATE_FROM=date_from, DATE_TO=date_to)
    if any(date.fromisoformat(v).isoformat() != v for v in dates.values()) or date_from >= date_to:
        raise ValueError('日期须为 YYYY-MM-DD 且开始早于结束')
    blocks = re.findall(r'```sql\n(.*?)\n```', TEMPLATE.read_text(), re.S)
    statements = re.findall(r'^DELETE FROM (\w+)\s+(WHERE [^;]+);', '\n'.join(blocks), re.M)
    if [table for table, _ in statements] != TABLES:
        raise ValueError('模板中的表或清理顺序异常')
    counts, deletes = [], []
    for table, condition in statements:
        if keep_log and table == 'gwb_gather_log':
            continue
        if ':GATHER_ID' not in condition or ':SYSTEM_ID' not in condition:
            raise ValueError('缺少任务或系统范围')
        for key, value in {**ids, **dates}.items():
            condition = condition.replace(':' + key, value)
        if ':' in condition:
            raise ValueError('模板包含未知参数')
        counts.append(f'SELECT COUNT(*) AS {table}_cnt FROM {table} {condition};')
        deletes.append(f'DELETE FROM {table} {condition};')
    lines = ['-- 断点重置覆盖该任务和系统的全部日期。先单独核对各表行数与共享引用。', *counts]
    if include_delete:
        lines.extend(['-- 仅在已授权、确认备份和事务能力并暂停采集后执行。执行后核对目标和范围外记录。', *deletes])
    return '\n\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('gather-id', 'scene-id', 'system-id', 'date-from', 'date-to'):
        parser.add_argument('--' + arg, required=True)
    parser.add_argument('--include-delete', action='store_true')
    parser.add_argument('--keep-log', action='store_true')
    try:
        print(generate(**vars(parser.parse_args())))
    except ValueError as exc:
        parser.error(str(exc))
