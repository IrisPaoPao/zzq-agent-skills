"""归档与撤销的文件保护回归测试，不依赖 SQL 翻译引擎。"""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs_database_script_organizer import organizer


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.src = self.root / 'temp/draft.groovy'
        self.bak = self.root / 'backup/draft.groovy'
        self.out = self.root / 'migration/new.groovy'
        self.schema = self.root / 'business/schema_version.sql'
        self.sharding = self.root / '行业应用/saas-sharding.yml.vm'
        for path, content in [(self.src, b'draft'), (self.schema, b'\xef\xbb\xbfold\r\n'),
                              (self.sharding, b'')]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

    def apply(self):
        organizer.apply_plan(self.root, {
            self.out: b'generated', self.schema: b'\xef\xbb\xbfold\r\nnew\n',
            self.sharding: b'updated',
        }, [(self.src, self.bak)], [{'file': 'business/schema_version.sql', 'lines': ['new\n']}],
            '', 'updated', {})

    def undo(self):
        with contextlib.redirect_stdout(io.StringIO()):
            organizer.undo_last_organize(self.root)

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob('*') if p.is_file()}

    def test_round_trip_restores_exact_bytes_including_empty_config(self):
        self.src.chmod(0o640)
        before = self.snapshot()
        self.apply()
        self.undo()
        self.assertEqual(before, self.snapshot())
        self.assertEqual(0o640, self.src.stat().st_mode & 0o777)

    def test_write_failure_restores_all_preexisting_files(self):
        before = self.snapshot()
        original = organizer._atomic_write
        def fail_schema(path, content):
            if path == self.schema and content.endswith(b'new\n'):
                raise OSError('simulated write failure')
            original(path, content)
        with patch.object(organizer, '_atomic_write', side_effect=fail_schema):
            with self.assertRaises(OSError):
                self.apply()
        self.assertEqual(before, self.snapshot())

    def test_undo_latest_archive_preserves_earlier_batch(self):
        self.apply()
        first = self.snapshot()
        first.pop(organizer.RECEIPT_FILENAME)
        second = self.root / 'migration/second.groovy'
        organizer.apply_plan(self.root, {second: b'second'}, [], [], None, None, {})
        # 第一次 undo 仅回退第 2 批，保留第 1 批产物并恢复第 1 批收据。
        self.undo()
        after_first_undo = self.snapshot()
        self.assertIn(organizer.RECEIPT_FILENAME, after_first_undo)
        after_first_undo.pop(organizer.RECEIPT_FILENAME)
        self.assertEqual(first, after_first_undo)
        # 第二次 undo 继续回退第 1 批，恢复到最初状态并清理收据。
        self.undo()
        after_second_undo = self.snapshot()
        self.assertNotIn(organizer.RECEIPT_FILENAME, after_second_undo)
        self.assertEqual(
            {
                'temp/draft.groovy': b'draft',
                'business/schema_version.sql': b'\xef\xbb\xbfold\r\n',
                '行业应用/saas-sharding.yml.vm': b'',
            },
            after_second_undo,
        )
        with self.assertRaises(organizer.OrganizeError):
            self.undo()

    def test_receipt_chain_depth_limit(self):
        total_batches = organizer.MAX_RECEIPT_HISTORY + 2
        for idx in range(total_batches):
            out = self.root / f'migration/batch_{idx}.groovy'
            organizer.apply_plan(self.root, {out: f'b{idx}'.encode()}, [], [], None, None, {'batch': idx})

        # 最多保留最近 MAX_RECEIPT_HISTORY 批收据。
        for _ in range(organizer.MAX_RECEIPT_HISTORY):
            self.undo()

        with self.assertRaises(organizer.OrganizeError):
            self.undo()

        remaining = self.snapshot()
        self.assertNotIn(organizer.RECEIPT_FILENAME, remaining)
        for idx in range(total_batches - organizer.MAX_RECEIPT_HISTORY):
            self.assertIn(f'migration/batch_{idx}.groovy', remaining)
        for idx in range(total_batches - organizer.MAX_RECEIPT_HISTORY, total_batches):
            self.assertNotIn(f'migration/batch_{idx}.groovy', remaining)

    def test_invalid_previous_receipt_rejected(self):
        import json
        self.apply()
        second = self.root / 'migration/second.groovy'
        organizer.apply_plan(self.root, {second: b'second'}, [], [], None, None, {})
        receipt = self.root / organizer.RECEIPT_FILENAME
        data = json.loads(receipt.read_text())
        data['previous_receipt'] = {'format_version': 1}
        receipt.write_text(json.dumps(data))
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError) as ctx:
            self.undo()
        self.assertIn('invalid previous_receipt', str(ctx.exception))
        self.assertEqual(before, self.snapshot())

    def test_cli_warns_when_existing_receipt_present(self):
        from bs_database_script_organizer import cli
        config_dir = self.root / '运营支撑门户/tool/config'
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / 'sys-config.table').write_text('tdsqlDatabaseDirList="mysql"\n', encoding='utf-8')
        draft = self.root / '运营支撑门户/temp/02_value_added/2026-12-01_a_01__demo_TDSQL_[1.5.0].groovy'
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text('SELECT 1;', encoding='utf-8')
        self.apply()

        stdout = io.StringIO()
        with patch.object(cli, 'validate', return_value=None):
            with patch.object(
                organizer,
                'execute_batch_transform',
                side_effect=lambda tasks, _: {t['id']: ('SELECT 1;', None, False) for t in tasks},
            ):
                with contextlib.redirect_stdout(stdout):
                    rc = cli.main(['--database-root', str(self.root), '--platform', 'operate', '--business', '02_value_added', '--dry-run'])
        self.assertEqual(0, rc)
        self.assertIn('[WARN] Existing .organize_receipt.json detected', stdout.getvalue())

    def test_symlink_in_receipt_target_is_rejected(self):
        self.apply()
        self.out.unlink()
        self.out.symlink_to(self.schema)
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            self.undo()
        self.assertTrue(self.out.is_symlink())
        self.assertEqual(before, self.snapshot())

    def test_sharding_preview_outputs_diff_without_changing_files(self):
        before = self.snapshot()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            organizer.print_sharding_diff('before\n', 'after\n', 'saas-sharding.yml.vm')
        self.assertIn('-before', output.getvalue())
        self.assertIn('+after', output.getvalue())
        self.assertEqual(before, self.snapshot())

    def test_user_edits_block_entire_undo(self):
        for changed in [self.src, self.out, self.schema, self.sharding, self.bak]:
            with self.subTest(path=changed):
                self.apply()
                changed.write_bytes(b'user change')
                before = self.snapshot()
                with self.assertRaises(organizer.OrganizeError):
                    self.undo()
                self.assertEqual(before, self.snapshot())
                # 每次恢复到独立的归档前状态，仅处理本测试临时文件。
                for p in self.root.rglob('*'):
                    if p.is_file():
                        p.unlink()
                self.src.write_bytes(b'draft')
                self.schema.write_bytes(b'\xef\xbb\xbfold\r\n')
                self.sharding.write_bytes(b'')

    def test_missing_backup_blocks_entire_undo(self):
        self.apply()
        self.bak.unlink()
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            self.undo()
        self.assertEqual(before, self.snapshot())

    def test_receipt_failure_rolls_back_and_preserves_previous_receipt(self):
        receipt = self.root / organizer.RECEIPT_FILENAME
        receipt.write_bytes(b'previous receipt')
        before = self.snapshot()
        original = organizer._atomic_write
        def fail_receipt(path, content):
            if path == receipt and content != b'previous receipt':
                raise OSError('simulated receipt failure')
            original(path, content)
        with patch.object(organizer, '_atomic_write', side_effect=fail_receipt):
            with self.assertRaises(OSError):
                self.apply()
        self.assertEqual(before, self.snapshot())

    def test_undo_failure_restores_archived_state_and_receipt(self):
        self.apply()
        before = self.snapshot()
        original = organizer._atomic_write
        def fail_schema(path, content):
            if path == self.schema and content == b'\xef\xbb\xbfold\r\n':
                raise OSError('simulated undo failure')
            original(path, content)
        with patch.object(organizer, '_atomic_write', side_effect=fail_schema):
            with self.assertRaises(OSError):
                self.undo()
        self.assertEqual(before, self.snapshot())

    def test_legacy_receipt_refused_without_changes(self):
        (self.root / organizer.RECEIPT_FILENAME).write_text('{"moves": [], "writes": []}')
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            self.undo()
        self.assertEqual(before, self.snapshot())

    def test_undo_dry_run_does_not_mutate(self):
        from bs_database_script_organizer.cli import main
        self.apply()
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            main(['--database-root', str(self.root), '--undo', '--dry-run'])
        self.assertEqual(before, self.snapshot())

    def test_backup_collision_rejected(self):
        self.bak.parent.mkdir()
        self.bak.write_bytes(b'older backup')
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            self.apply()
        self.assertEqual(before, self.snapshot())

    def test_undo_receipt_path_escape_rejected(self):
        import json
        self.apply()
        receipt = self.root / organizer.RECEIPT_FILENAME
        data = json.loads(receipt.read_text())
        data['files'][0]['path'] = '../outside.groovy'
        receipt.write_text(json.dumps(data))
        before = self.snapshot()
        with self.assertRaises(organizer.OrganizeError):
            self.undo()
        self.assertEqual(before, self.snapshot())


    def test_plan_business_only_for_sharded_tables(self):
        # 验证普通表（sub_and_not_create=False）不写入 business/ 和 schema_version.sql，
        # 仅分表分库（sub_and_not_create=True）才写入。
        config_dir = self.root / '行业应用/tool/config'
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / 'sys-config.table').write_text('tdsqlDatabaseDirList="tdsql"\noracleDatabaseDirList="oracle"\n')
        (config_dir / 'check-rule.yml').write_text('')
        
        script_file = self.root / 'temp/2026-09-09_author_01__test_TDSQL_[1.0.0].groovy'
        script_file.parent.mkdir(parents=True, exist_ok=True)
        script_file.write_text('// script')
        script = organizer.parse_script(script_file, 'industry', '18_data_gateway', None)
        group = organizer.Group((script,), 'industry', '18_data_gateway', '1.0.0', None)

        # 1. 普通表：sub_and_not_create = False
        with patch.object(organizer, 'execute_batch_transform', return_value={
            f"{script_file.relative_to(self.root).as_posix()}::tdsql": ("sql", None, False),
            f"{script_file.relative_to(self.root).as_posix()}::TDSQL_LEGACY": ("sql", None, False),
        }):
            writes, moves, schema_appends, _, _ = organizer.plan(self.root, [group], '20260909')
            # 不应该有任何 business/ 下的写操作，schema_appends 应该为空
            business_writes = [p for p in writes if 'business' in str(p)]
            self.assertEqual([], business_writes)
            self.assertEqual([], schema_appends)

        # 2. 分表分库：sub_and_not_create = True
        with patch.object(organizer, 'execute_batch_transform', return_value={
            f"{script_file.relative_to(self.root).as_posix()}::tdsql": ("sql", None, True),
            f"{script_file.relative_to(self.root).as_posix()}::TDSQL_LEGACY": ("sql", None, True),
        }):
            writes, moves, schema_appends, _, _ = organizer.plan(self.root, [group], '20260909')
            # 应该有 business/ 下的写操作和 schema_appends
            business_writes = [p for p in writes if 'business' in str(p) and not str(p).endswith('schema_version.sql')]
            self.assertEqual(1, len(business_writes))
            self.assertEqual(1, len(schema_appends))


class PlanScopeTests(unittest.TestCase):
    def check_isolated_scripts(self, directories, separator):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / '行业应用/tool/config'
            config.mkdir(parents=True)
            (config / 'sys-config.table').write_text('tdsqlDatabaseDirList="tdsql"\n')
            filename = f'2026-11-06_author_01{separator}shared_TDSQL_[1.0.0].groovy'
            expected = {}
            for number, location in enumerate(directories, 1):
                script = root / '行业应用/temp' / location / filename
                script.parent.mkdir(parents=True)
                script.write_text(f'SELECT {number};')
                expected[script] = script.read_bytes()

            def transform(tasks, platform_root):
                self.assertEqual(len(tasks), len({task['id'] for task in tasks}))
                return {task['id']: (Path(task['file_path']).read_text(), None, True)
                        for task in tasks}

            scripts = organizer.discover(root, 'industry', None, None, None)
            with patch.object(organizer, 'execute_batch_transform', side_effect=transform):
                writes, moves, _, _, _ = organizer.plan(root, organizer.groups(scripts), '20261106')
            for script in scripts:
                output = organizer.migration_general(
                    root, script.platform, script.business, script.version, script.child,
                ) / 'tdsql' / organizer.output_name(script, 1)
                legacy = organizer.business_directory(root, script.business, script.child) / script.version / output.name
                self.assertEqual(expected[script.path], writes[output])
                self.assertEqual(expected[script.path], writes[legacy])
            self.assertEqual(set(expected), {source for source, _ in moves})

    def test_same_filename_across_businesses_keeps_each_translation(self):
        self.check_isolated_scripts(['01_standard', '18_data_gateway'], '__')

    def test_same_filename_across_project_children_keeps_each_translation(self):
        self.check_isolated_scripts(['07_projectized/350001_law', '07_projectized/440001_his'], '__')

    def test_normalized_filenames_across_businesses_keep_each_source(self):
        self.check_isolated_scripts(['01_standard', '18_data_gateway'], '_')

    def test_normalized_filenames_across_project_children_keep_each_source(self):
        self.check_isolated_scripts(['07_projectized/350001_law', '07_projectized/440001_his'], '_')


if __name__ == '__main__':
    unittest.main()
