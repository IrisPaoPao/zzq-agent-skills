from pathlib import Path
import runpy
import unittest

generate = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/generate_cleanup.py'))['generate']
ARGS = ['6203537512649891840', '7', '9', '2026-11-01', '2026-12-01']


class GeneratorTests(unittest.TestCase):
    def test_default_preview_and_exact_ids(self):
        sql = generate(*ARGS)
        self.assertNotIn('DELETE', sql)
        self.assertEqual(sql.count('SELECT COUNT(*)'), 7)
        self.assertIn(ARGS[0], sql)
        self.assertNotIn(':', sql)

    def test_identical_filters(self):
        for keep, n in [(True, 6), (False, 7)]:
            sql = generate(*ARGS, include_delete=True, keep_log=keep)
            parts = [s.split(' FROM ', 1)[1] for s in sql.split(';') if ' FROM ' in s]
            self.assertEqual(len(parts), n * 2)
            self.assertEqual(parts[:n], parts[n:])
            self.assertEqual('gwb_gather_log' in sql, not keep)

    def test_invalid_inputs(self):
        for i, value in [(0, '1 OR 1'), (1, '-5'), (2, '0'), (0, str(2**63)),
                         (3, '2026-02-30'), (4, ARGS[3]), (4, '2026-01-01')]:
            args = ARGS.copy()
            args[i] = value
            with self.assertRaises(ValueError):
                generate(*args)
