"""Groovy 兼容性校验与翻译产物完整性检查测试，不依赖 Java 翻译引擎。"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from bs_database_script_organizer import organizer


class GroovyCompatibilityTests(unittest.TestCase):
    def test_valid_single_line_guards_and_sql_literals_pass(self):
        script = """\
// def fakeVar = false
/* multiline = assignment in comment */
if (missTable("t_demo")) {
    executeMultiCommand(\"\"\"
        CREATE TABLE t_demo (
            rec_id bigint(20) NOT NULL,
            rec_modified_time datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            note varchar(100) DEFAULT '; UPDATE fake SET x = 1'
        );
    \"\"\")
} else {
    println("skip create");
}

if (notExist("select 1 from sys_config where fkey = 'http://example.com'")) {
    executeMultiCommand(\"\"\"
        INSERT INTO sys_config (fid, fkey) VALUES ('1', 'k1');
        UPDATE sys_config SET fvalue = 'v1' WHERE fkey = 'k1';
    \"\"\")
} else {
    println("already exists");
}
"""
        organizer.validate_groovy_compatibility(Path("demo.groovy"), script)
        organizer.verify_translation_integrity(Path("demo.groovy"), "mysql", script, script)

    def test_multiline_triple_quoted_not_exist_rejected(self):
        script = """\
if (notExist(\"\"\"
    SELECT 1 FROM auth_temp_permission_item
    WHERE permission_id = 1
\"\"\")) {
    executeMultiCommand(\"\"\"
        INSERT INTO auth_temp_permission_item (rec_id) VALUES (1);
    \"\"\")
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.validate_groovy_compatibility(Path("bad_multiline.groovy"), script)
        self.assertIn("notExist", str(ctx.exception))
        self.assertIn("第 1 行", str(ctx.exception))

    def test_multiline_concatenated_not_exist_rejected(self):
        script = """\
if (notExist("SELECT 1 "
        + "FROM auth_temp_function WHERE code = 'x'")) {
    executeMultiCommand("INSERT INTO t (a) VALUES (1);")
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.validate_groovy_compatibility(Path("bad_concat.groovy"), script)
        self.assertIn("notExist", str(ctx.exception))

    def test_custom_variable_declaration_rejected(self):
        for decl in ("def templateChanged = false", "boolean flag = false"):
            with self.subTest(decl=decl):
                script = f"// header\n{decl}\n"
                with self.assertRaises(organizer.OrganizeError) as ctx:
                    organizer.validate_groovy_compatibility(Path("bad_var.groovy"), script)
                self.assertIn("自定义 Groovy 变量", str(ctx.exception))

    def test_custom_variable_assignment_rejected(self):
        script = """\
if (notExist("select 1 from t where id = 1")) {
    executeMultiCommand("INSERT INTO t (id) VALUES (1);")
    templateChanged = true
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.validate_groovy_compatibility(Path("bad_assign.groovy"), script)
        self.assertIn("templateChanged = true", str(ctx.exception))


class TranslationIntegrityTests(unittest.TestCase):
    def _sample_source(self, count: int = 10) -> str:
        blocks = []
        for idx in range(count):
            blocks.append(
                f'if (notExist("select 1 from t where id = {idx}")) {{\n'
                f'    executeMultiCommand("""INSERT INTO t (id) VALUES ({idx});""")\n'
                f'}} else {{\n    println("skip {idx}");\n}}'
            )
        return "\n".join(blocks)

    def test_synthetic_if_null_rejected(self):
        src = self._sample_source(1)
        out = """\
if (null) {
    executeMultiCommand(\"\"\"INSERT INTO t (id) VALUES (0);\"\"\")
} else {
    println("skip 0");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.verify_translation_integrity(Path("a.groovy"), "mysql", src, out)
        self.assertIn("if (null)", str(ctx.exception))

    def test_dropped_guard_and_insert_counts_rejected(self):
        src = self._sample_source(10)
        out = self._sample_source(2)
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.verify_translation_integrity(Path("a.groovy"), "mysql", src, out)
        msg = str(ctx.exception)
        self.assertIn("notExist count dropped (10 -> 2)", msg)
        self.assertIn("INSERT statement count dropped (10 -> 2)", msg)

    def test_sharding_expansion_increasing_counts_passes(self):
        src = """\
if (missTable("t_bill")) {
    executeMultiCommand(\"\"\"CREATE TABLE t_bill (rec_id bigint NOT NULL);\"\"\")
} else {
    println("skip");
}
"""
        out = src + "\n" + src.replace("t_bill", "t_bill_202601")
        organizer.verify_translation_integrity(Path("shard.groovy"), "mysql", src, out)

    def test_mysql_empty_column_comment_rejected(self):
        src = """\
if (missColumn("ZHSF_BASE_TEMPLATE", "ARREARS_REMINDER_MODE")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE ZHSF_BASE_TEMPLATE ADD COLUMN ARREARS_REMINDER_MODE VARCHAR(20) COMMENT '欠费提醒方式';
    \"\"\")
} else {
    println("skip");
}
"""
        out = """\
if (missColumn("ZHSF_BASE_TEMPLATE", "ARREARS_REMINDER_MODE")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE ZHSF_BASE_TEMPLATE ADD COLUMN ARREARS_REMINDER_MODE VARCHAR(20) COMMENT '';
    \"\"\")
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.verify_translation_integrity(Path("alter.groovy"), "mysql", src, out)
        self.assertIn("non-empty DDL comment count dropped (1 -> 0)", str(ctx.exception))
        self.assertIn("--allow-comment-loss", str(ctx.exception))

    def test_oracle_dropped_comment_on_column_rejected(self):
        src = """\
if (missColumn("ZHSF_BASE_TEMPLATE", "ARREARS_REMINDER_MODE")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE ZHSF_BASE_TEMPLATE ADD ARREARS_REMINDER_MODE VARCHAR2(20);
        COMMENT ON COLUMN ZHSF_BASE_TEMPLATE.ARREARS_REMINDER_MODE IS '欠费提醒方式';
    \"\"\")
} else {
    println("skip");
}
"""
        out = """\
if (missColumn("ZHSF_BASE_TEMPLATE", "ARREARS_REMINDER_MODE")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE ZHSF_BASE_TEMPLATE ADD ARREARS_REMINDER_MODE VARCHAR2(20);
    \"\"\")
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.verify_translation_integrity(Path("alter.groovy"), "oracle", src, out)
        msg = str(ctx.exception)
        self.assertIn("COMMENT ON statement count dropped (1 -> 0)", msg)
        self.assertIn("non-empty DDL comment count dropped (1 -> 0)", msg)

    def test_oracle_empty_comment_on_column_rejected(self):
        src = """\
if (missColumn("T_DEMO", "COL_A")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE T_DEMO ADD COL_A VARCHAR2(20);
        COMMENT ON COLUMN T_DEMO.COL_A IS '说明';
    \"\"\")
} else {
    println("skip");
}
"""
        out = """\
if (missColumn("T_DEMO", "COL_A")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE T_DEMO ADD COL_A VARCHAR2(20);
        COMMENT ON COLUMN T_DEMO.COL_A IS '';
    \"\"\")
} else {
    println("skip");
}
"""
        with self.assertRaises(organizer.OrganizeError) as ctx:
            organizer.verify_translation_integrity(Path("alter.groovy"), "oracle", src, out)
        self.assertIn("non-empty DDL comment count dropped (1 -> 0)", str(ctx.exception))

    def test_dml_string_literal_containing_comment_keyword_passes(self):
        src = """\
if (notExist("select 1 from sys_config where fkey = 'k1'")) {
    executeMultiCommand(\"\"\"
        INSERT INTO sys_config (fid, fvalue) VALUES ('1', 'COMMENT ''x'' demo');
    \"\"\")
} else {
    println("skip");
}
"""
        out = """\
if (notExist("select 1 from sys_config where fkey = 'k1'")) {
    executeMultiCommand(\"\"\"
        INSERT INTO sys_config (fid, fvalue) VALUES ('1', 'normalized');
    \"\"\")
} else {
    println("skip");
}
"""
        organizer.verify_translation_integrity(Path("dml.groovy"), "mysql", src, out)

    def test_sharding_expansion_with_comments_passes(self):
        src = """\
if (missTable("t_bill")) {
    executeMultiCommand(\"\"\"
        CREATE TABLE t_bill (
            rec_id bigint NOT NULL COMMENT '主键'
        ) COMMENT='账单表';
    \"\"\")
} else {
    println("skip");
}
"""
        out = src + "\n" + src.replace("t_bill", "t_bill_202601")
        organizer.verify_translation_integrity(Path("shard.groovy"), "mysql", src, out)

    def test_allow_comment_loss_permits_comment_drop_with_warning(self):
        src = """\
if (missColumn("T_DEMO", "COL_A")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE T_DEMO ADD COLUMN COL_A VARCHAR(20) COMMENT '中文注释';
    \"\"\")
} else {
    println("skip");
}
"""
        out_comment_lost = """\
if (missColumn("T_DEMO", "COL_A")) {
    executeMultiCommand(\"\"\"
        ALTER TABLE T_DEMO ADD COLUMN COL_A VARCHAR(20) COMMENT '';
    \"\"\")
} else {
    println("skip");
}
"""
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            organizer.verify_translation_integrity(
                Path("alter.groovy"), "mysql", src, out_comment_lost, allow_comment_loss=True
            )
        self.assertIn("[WARN]", stderr.getvalue())
        self.assertIn("non-empty DDL comment count dropped", stderr.getvalue())

        # 结构损坏（如 if (null)）即使开启 allow_comment_loss 也必须严格拦截。
        broken_out = out_comment_lost.replace('missColumn("T_DEMO", "COL_A")', "null")
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(organizer.OrganizeError) as ctx:
                organizer.verify_translation_integrity(
                    Path("alter.groovy"), "mysql", src, broken_out, allow_comment_loss=True
                )
        self.assertIn("if (null)", str(ctx.exception))


class PlanGuardIntegrationTests(unittest.TestCase):
    def _setup_operate_root(self, root: Path, oracle_dirs: str = "") -> None:
        config_dir = root / "运营支撑门户" / "tool" / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        (config_dir / "sys-config.table").write_text(
            f'tdsqlDatabaseDirList="mysql,h2"\noracleDatabaseDirList="{oracle_dirs}"\n',
            encoding="utf-8",
        )
        (config_dir / "check-rule.yml").write_text("", encoding="utf-8")

    def test_plan_rejects_oracle_draft_when_oracle_dir_list_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_operate_root(root, oracle_dirs="")
            draft = root / "运营支撑门户/temp/02_value_added/2026-12-01_a_01__demo_ORACLE_[1.5.0].groovy"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text('executeMultiCommand("INSERT INTO t (id) VALUES (1);")', encoding="utf-8")
            scripts = organizer.discover(root, "operate", "02_value_added", None, None)
            with patch.object(organizer, "execute_batch_transform") as mock_xform:
                with self.assertRaises(organizer.OrganizeError) as ctx:
                    organizer.plan(root, organizer.groups(scripts), "20261201")
            mock_xform.assert_not_called()
            self.assertIn("no target dialect configured for ORACLE", str(ctx.exception))

    def test_plan_rejects_incompatible_groovy_before_transform(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_operate_root(root)
            draft = root / "运营支撑门户/temp/02_value_added/2026-12-01_a_01__demo_TDSQL_[1.5.0].groovy"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text("def changed = false\n", encoding="utf-8")
            scripts = organizer.discover(root, "operate", "02_value_added", None, None)
            with patch.object(organizer, "execute_batch_transform") as mock_xform:
                with self.assertRaises(organizer.OrganizeError) as ctx:
                    organizer.plan(root, organizer.groups(scripts), "20261201")
            mock_xform.assert_not_called()
            self.assertIn("Groovy compatibility check failed", str(ctx.exception))

    def test_plan_rejects_corrupted_translation_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_operate_root(root)
            draft = root / "运营支撑门户/temp/02_value_added/2026-12-01_a_01__demo_TDSQL_[1.5.0].groovy"
            draft.parent.mkdir(parents=True, exist_ok=True)
            src = (
                'if (notExist("select 1 from t where id = 1")) {\n'
                '    executeMultiCommand("INSERT INTO t (id) VALUES (1);")\n'
                '} else {\n    println("skip");\n}\n'
            )
            draft.write_text(src, encoding="utf-8")
            scripts = organizer.discover(root, "operate", "02_value_added", None, None)
            with patch.object(
                organizer,
                "execute_batch_transform",
                side_effect=lambda tasks, _: {
                    t["id"]: (
                        'if (null) {\n    println("broken");\n}\n' if t["target"] == "mysql" else src,
                        None,
                        False,
                    )
                    for t in tasks
                },
            ):
                with self.assertRaises(organizer.OrganizeError) as ctx:
                    organizer.plan(root, organizer.groups(scripts), "20261201")
                self.assertIn("translation integrity check failed", str(ctx.exception))

    def test_plan_comment_loss_blocked_by_default_and_allowed_by_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_operate_root(root)
            draft = root / "运营支撑门户/temp/02_value_added/2026-12-01_a_01__demo_TDSQL_[1.5.0].groovy"
            draft.parent.mkdir(parents=True, exist_ok=True)
            src = (
                'if (missColumn("T_DEMO", "COL_A")) {\n'
                '    executeMultiCommand("ALTER TABLE T_DEMO ADD COLUMN COL_A VARCHAR(20) COMMENT \'说明\';")\n'
                '} else {\n    println("skip");\n}\n'
            )
            lost = src.replace("COMMENT '说明'", "COMMENT ''")
            draft.write_text(src, encoding="utf-8")
            scripts = organizer.discover(root, "operate", "02_value_added", None, None)
            with patch.object(
                organizer,
                "execute_batch_transform",
                side_effect=lambda tasks, _: {t["id"]: (lost, None, False) for t in tasks},
            ):
                with self.assertRaises(organizer.OrganizeError) as ctx:
                    organizer.plan(root, organizer.groups(scripts), "20261201")
                self.assertIn("non-empty DDL comment count dropped", str(ctx.exception))

                with contextlib.redirect_stderr(io.StringIO()) as err:
                    writes, _, _, _, _ = organizer.plan(
                        root, organizer.groups(scripts), "20261201", allow_comment_loss=True
                    )
                self.assertTrue(writes)
                self.assertIn("[WARN]", err.getvalue())


if __name__ == "__main__":
    unittest.main()
