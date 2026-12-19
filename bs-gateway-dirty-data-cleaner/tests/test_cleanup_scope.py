"""用实际 Skill SQL 模板核对任务、日期和共享父记录的清理边界。"""

import re
import sqlite3
import unittest
from pathlib import Path


class CleanupScopeTests(unittest.TestCase):
    def setUp(self):
        skill = Path(__file__).resolve().parents[1] / 'references' / 'cleanup.md'
        blocks = re.findall(r'```sql\n(.*?)\n```', skill.read_text(), re.S)
        template = next(block for block in blocks if 'DELETE FROM gwb_original_index' in block)
        # SQLite 仅替换日期字面量语法，过滤条件直接执行源模板。
        template = re.sub(r"DATE ':(DATE_FROM|DATE_TO)'", r':\1', template)
        self.statements = [statement.strip() for statement in template.split(';') if statement.strip()]
        self.params = {'GATHER_ID': 101, 'SCENE_ID': 7, 'SYSTEM_ID': 9,
                       'DATE_FROM': '2026-11-01', 'DATE_TO': '2026-12-01'}
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript('''
            CREATE TABLE gwb_original_index (
                rec_id INT, gather_id INT, scenario_id INT, system_id INT,
                transaction_date TEXT, session_id INT, batch_id INT);
            CREATE TABLE gwb_original_data (
                rec_id INT, scene_id INT, system_id INT, transaction_date TEXT, data_source_index_id INT);
            CREATE TABLE gwb_original_item (rec_id INT, pid INT, transaction_date TEXT);
            CREATE TABLE gwb_data_source_session (rec_id INT);
            CREATE TABLE gwb_data_source_batch (rec_id INT);
        ''')
        indexes = [
            (11, 101, 7, 9, '2026-11-01', 31, 41),
            (12, 101, 7, 9, '2026-11-02', 32, 42),
            (13, 102, 7, 9, '2026-11-02', 34, 44),
            (14, 101, 7, 9, '2026-10-31', 32, 42),
            (15, None, 7, 9, '2026-11-03', 35, 45),
            (16, 101, 7, 9, '2026-11-03', 34, 44),
            (17, 101, 7, 99, '2026-11-03', 36, 46),
            (18, 101, 7, 9, '2026-11-03', 36, 46),
            (19, 101, 7, 9, '2026-12-01', 32, 42),
            (20, 101, 7, 9, '2026-11-03', 35, 45),
        ]
        self.db.executemany('INSERT INTO gwb_original_index VALUES (?,?,?,?,?,?,?)', indexes)
        self.db.executemany('INSERT INTO gwb_original_data VALUES (?,?,?,?,?)',
                            [(row[0] + 100, row[2], row[3], row[4], row[0]) for row in indexes])
        self.db.execute("INSERT INTO gwb_original_data VALUES (199,7,9,'2026-11-01',999)")
        self.db.executemany('INSERT INTO gwb_original_item VALUES (?,?,?)',
                            [(row[0] + 200, row[0] + 100, row[4]) for row in indexes])
        self.db.execute("INSERT INTO gwb_original_item VALUES (299,199,'2026-11-01')")
        self.db.executemany('INSERT INTO gwb_data_source_session VALUES (?)', [(n,) for n in range(31, 37)])
        self.db.executemany('INSERT INTO gwb_data_source_batch VALUES (?)', [(n,) for n in range(41, 47)])

    def clean(self):
        for statement in self.statements:
            self.db.execute(statement, self.params)

    def ids(self, table):
        return {row[0] for row in self.db.execute(f'SELECT rec_id FROM {table}')}

    def test_other_tasks_dates_and_unknown_ownership_survive(self):
        self.clean()
        self.assertEqual({13, 14, 15, 17, 19}, self.ids('gwb_original_index'))
        self.assertEqual({213, 214, 215, 217, 219, 299}, self.ids('gwb_original_item'))

    def test_old_data_without_gather_column_is_scoped_through_index(self):
        self.clean()
        self.assertEqual({113, 114, 115, 117, 119, 199}, self.ids('gwb_original_data'))

    def test_shared_sessions_and_batches_are_preserved(self):
        self.clean()
        self.assertEqual({32, 33, 34, 35, 36}, self.ids('gwb_data_source_session'))
        self.assertEqual({42, 43, 44, 45, 46}, self.ids('gwb_data_source_batch'))

    def test_preview_count_matches_deleted_items_and_retry_is_empty(self):
        count = self.db.execute(self.statements[0], self.params).fetchone()[0]
        before = len(self.ids('gwb_original_item'))
        self.clean()
        self.assertEqual(5, count)
        self.assertEqual(count, before - len(self.ids('gwb_original_item')))
        snapshot = [self.ids(table) for table in ['gwb_original_index', 'gwb_original_data', 'gwb_original_item']]
        self.clean()
        self.assertEqual(snapshot, [self.ids(table) for table in ['gwb_original_index', 'gwb_original_data', 'gwb_original_item']])


if __name__ == '__main__':
    unittest.main()
