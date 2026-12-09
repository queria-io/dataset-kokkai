import tempfile
import unittest
from pathlib import Path

import duckdb

from pipelines.rename_published import COLUMNS, TABLES, rename_published


def lake(working: Path, data: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("INSTALL ducklake; LOAD ducklake; INSTALL sqlite; LOAD sqlite;")
    con.execute(f"ATTACH 'ducklake:{working}' AS lake (META_TYPE 'sqlite', DATA_PATH '{data}/', DATA_INLINING_ROW_LIMIT 0)")
    return con


class RenamePublishedTest(unittest.TestCase):
    def test_renames_old_names_once(self):
        with tempfile.TemporaryDirectory() as d:
            working, data = Path(d) / "work.sqlite", Path(d) / "data"
            con = lake(working, data)
            # 公開中のバージョンと同じく、旧い名前の表と列を作る
            old_tables = {new: old for _, old, new in TABLES}
            for schema, table, old, _ in COLUMNS:
                name = old_tables.get(table, table)
                con.execute(f"CREATE SCHEMA IF NOT EXISTS lake.{schema}")
                con.execute(f"CREATE TABLE IF NOT EXISTS lake.{schema}.{name} (kept INTEGER)")
                con.execute(f"ALTER TABLE lake.{schema}.{name} ADD COLUMN {old} VARCHAR")
                con.execute(f"INSERT INTO lake.{schema}.{name} (kept) VALUES (1)")
            con.close()

            first = rename_published(str(working))
            self.assertEqual(len(first), len(TABLES) + len(COLUMNS))
            self.assertEqual(rename_published(str(working)), [])

            con = lake(working, data)
            for schema, table, old, new in COLUMNS:
                columns = {c for (c,) in con.execute(
                    "SELECT column_name FROM duckdb_columns() WHERE database_name = 'lake' AND schema_name = ? AND table_name = ?",
                    [schema, table],
                ).fetchall()}
                self.assertIn(new, columns)
                self.assertNotIn(old, columns)
                self.assertGreater(con.execute(f"SELECT count(*) FROM lake.{schema}.{table}").fetchone()[0], 0)

    def test_does_nothing_without_working_catalog(self):
        self.assertEqual(rename_published(None), [])


if __name__ == "__main__":
    unittest.main()
