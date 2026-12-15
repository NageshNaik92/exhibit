import re
import sqlite3
import unittest

from tests.helpers import ROOT

from exhibit_core import gate

try:
    import duckdb  # only where it's installed: Exhibit itself never needs it
except ImportError:
    duckdb = None

SKILL = ROOT / "skills" / "exhibit"
REFS = SKILL / "references"
DIALECTS = ("bigquery", "databricks", "duckdb", "mysql", "oracle", "postgres", "redshift", "snowflake", "sqlserver")
FORBIDDEN = re.compile(r"\b(DELETE|UPDATE|INSERT|MERGE|DROP|TRUNCATE|ALTER|CREATE|REPLACE|GRANT|REVOKE|UNDROP|COPY|CALL|EXECUTE)\b",
                       re.I)
FIRST_WORD = ("SELECT", "WITH", "DESCRIBE", "SHOW")


def read(name):
    return (REFS / name).read_text(encoding="utf-8")


def data_files():
    return ["data-checks.md", "runners.md"] + ["sql/%s.md" % name for name in DIALECTS]


def sql_blocks(text):
    return re.findall(r"```sql\n(.*?)```", text, re.S)


def all_blocks(text):
    return re.findall(r"```\w*\n(.*?)```", text, re.S)


def queries(text):
    """Return {comment: query} for each ```sql block that starts with a -- comment."""
    found = {}
    for block in sql_blocks(text):
        comment, _, query = block.partition("\n")
        found[comment.lstrip("- ").strip()] = query.strip()
    return found


class GuideTest(unittest.TestCase):
    def test_says_when_the_checks_apply(self):
        guide = read("data-checks.md")
        for part in ("`*.sql`", "`models/`", "`snapshots/`", "`seeds/`", "`macros/`", "`dbt_project.yml`", "notebook",
                     "tables, models, pipelines, loads or migrations", "You don't need to be told which checks to run"):
            self.assertIn(part, guide)

    def test_lists_every_check_with_when_it_passes(self):
        rows = dict(re.findall(r"(?m)^\| (D\d) \| (.+)$", read("data-checks.md")))
        self.assertEqual(sorted(rows), ["D%d" % n for n in range(1, 9)])
        for check, row in rows.items():
            self.assertEqual(row.count("|"), 3, check)  # check, runs, PASS when

    def test_gives_the_rules(self):
        guide = read("data-checks.md")
        for part in ("q/00-baseline.csv", "q/01-d1-fct_orders.sql", "q/01-d1-fct_orders.csv", "**Read-only queries only.**",
                     "`UNVERIFIED (key unknown)`", "`UNVERIFIED (no warehouse access in this session)`",
                     "`baseline: none (new model)`", "Never guess a key", "dbt `unique` test", "`primary key` constraint",
                     "A change you can't explain is a `FAIL`", "Don't use a sample or an approximate count"):
            self.assertIn(part, guide)

    def test_every_database_has_every_check(self):
        for name in DIALECTS:
            with self.subTest(database=name):
                text = read("sql/%s.md" % name)
                ids = {comment.split()[0] for comment in queries(text)}
                self.assertLessEqual({"D1", "D2", "D3", "D4", "D5", "D6", "D8"}, ids)
                self.assertIn("**D7:** `dbt build --select", text)
                self.assertIn("**No baseline?**", text)
                self.assertIn("**Hash instead of keys,**", text)

    def test_runners_in_order(self):
        guide = read("runners.md")
        order = [row.split("|")[3].strip(" `") for row in re.findall(r"(?m)^\| \d+ \|.*$", guide)]
        self.assertEqual(order[:12], ["dbt", "snow", "snowsql", "duckdb", "psql", "bq", "sqlite3", "sqlcmd", "mysql",
                                      "mariadb", "sqlplus", "dbsqlcli"])
        self.assertIn("MCP", guide)
        self.assertIn("UNVERIFIED (no warehouse access in this session)", guide)
        self.assertIn("Never type a password", guide)

    def test_skill_links_the_guide(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(references/data-checks.md)", skill)
        for name in ["runners"] + ["sql/" + d for d in DIALECTS]:
            self.assertIn("(%s.md)" % name, read("data-checks.md"))


class ReadOnlyTest(unittest.TestCase):
    def test_no_query_changes_data(self):
        count = 0
        for name in data_files():
            text = read(name)
            spans = all_blocks(text) + [s for s in re.findall(r"`([^`\n]+)`", text) if re.search(r"\bSELECT\b", s, re.I)]
            for span in spans:
                count += 1
                with self.subTest(file=name, query=span[:60]):
                    self.assertIsNone(FORBIDDEN.search(span))
            for block in sql_blocks(text):
                body = "\n".join(line for line in block.splitlines() if not line.startswith("--")).strip()
                self.assertTrue(body.upper().startswith(FIRST_WORD), "%s: %s" % (name, body[:60]))
        self.assertGreater(count, 40)

    def test_no_password_in_a_command(self):
        for name in data_files():
            for span in [s for s in re.findall(r"`([^`\n]+)`", read(name)) if " " in s]:  # commands, not a flag named in a sentence
                with self.subTest(file=name, command=span[:40]):
                    self.assertNotRegex(span, r"(?:^|\s)(?:-P|-p\S|--password)\b")

    def test_the_scan_would_catch_one(self):
        for bad in ("DELETE FROM t", "create or replace table t as select 1", "UPDATE t SET a = 1", "drop table t"):
            self.assertIsNotNone(FORBIDDEN.search(bad))


class RunTest(unittest.TestCase):
    """The standard queries in data-checks.md, run in SQLite, find what they're meant to find."""

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE src (order_id INTEGER, amount REAL);
            INSERT INTO src VALUES (1, 10), (2, 20), (3, 30), (4, 40);
            CREATE TABLE good AS SELECT order_id, amount, 'x' AS discount FROM src;
            CREATE TABLE bad (order_id INTEGER, amount REAL, discount TEXT);
            INSERT INTO bad VALUES (1, 10, 'x'), (2, 20, NULL), (2, 20, 'x'), (NULL, 5, NULL), (9, 90, 'x');
            CREATE TABLE lines (order_id INTEGER, line INTEGER);
            INSERT INTO lines VALUES (1, 1), (1, 2), (2, 1), (2, 1);
        """)
        self.queries = queries(read("data-checks.md"))

    def run_check(self, prefix, table, key="order_id"):
        (query,) = [q for c, q in self.queries.items() if c.startswith(prefix)]
        query = query.replace("{t}", table).replace("{k}", key).replace("{src}", "src")
        return self.db.execute(query.replace("{c}", "discount").replace("{m}", "amount")).fetchone()

    def test_nothing_oracle_rejects(self):
        for query in self.queries.values():
            self.assertNotRegex(query, r"\)\s+AS\s+\w+\s*$", "Oracle doesn't allow AS before a subquery's name")

    def test_mysql_queries_find_the_same(self):
        """The MySQL guide's queries, including the one without EXCEPT, give the same answers."""
        self.db.execute("ATTACH ':memory:' AS analytics")
        self.db.executescript("CREATE TABLE analytics.stg_orders AS SELECT * FROM src;"
                              "CREATE TABLE analytics.fct_orders AS SELECT * FROM bad;")
        got = {c: self.db.execute(q).fetchall() for c, q in queries(read("sql/mysql.md")).items() if not c.startswith("D5")}
        self.assertEqual(got["D2 key is unique"], [(5, 3)])
        self.assertEqual(got["D2 examples of duplicated keys"], [(2, 2)])
        self.assertEqual(got["D3 key is never null"], [(1,)])
        self.assertEqual(got["D4 both directions, with EXCEPT"], [(2, 2)])
        self.assertEqual(got["D4 both directions, without EXCEPT"], [(2, 2)])
        self.assertEqual(got["D6 nulls in each changed column"], [(2,)])

    def test_the_guide_has_each_query(self):
        self.assertEqual(sorted(c.split()[0] for c in self.queries), ["D1", "D2", "D2", "D3", "D4", "D4", "D6", "D8"])

    def test_a_correct_table_passes(self):
        self.assertEqual(self.run_check("D1", "good"), (4,))
        self.assertEqual(self.run_check("D2 key is unique: rows", "good"), (4, 4))
        self.assertEqual(self.run_check("D2 key is unique: duplicated", "good"), (0,))
        self.assertEqual(self.run_check("D3", "good"), (0,))
        self.assertEqual(self.run_check("D4 keys in the source", "good"), (0,))
        self.assertEqual(self.run_check("D4 keys in the table", "good"), (0,))
        self.assertEqual(self.run_check("D6", "good"), (0,))
        self.assertEqual(self.run_check("D8", "good"), (100,))

    def test_a_wrong_table_fails(self):
        self.assertEqual(self.run_check("D1", "bad"), (5,))
        self.assertEqual(self.run_check("D2 key is unique: rows", "bad"), (5, 3))
        self.assertEqual(self.run_check("D2 key is unique: duplicated", "bad"), (1,))
        self.assertEqual(self.run_check("D3", "bad"), (1,))
        self.assertEqual(self.run_check("D4 keys in the source", "bad"), (2,))  # 3 and 4
        self.assertEqual(self.run_check("D4 keys in the table", "bad"), (2,))  # 9 and the null
        self.assertEqual(self.run_check("D6", "bad"), (2,))
        self.assertEqual(self.run_check("D8", "bad"), (145,))

    def test_a_key_of_two_columns(self):
        self.assertEqual(self.run_check("D2 key is unique: duplicated", "lines", "order_id, line"), (1,))


@unittest.skipUnless(duckdb, "DuckDB isn't installed")
class DuckDBTest(unittest.TestCase):
    """Every query in sql/duckdb.md runs as written, and finds the fan-out."""

    def test_queries_run(self):
        db = duckdb.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE stg_orders AS SELECT * FROM (VALUES (1, 10.0), (2, 20.0), (3, 30.0)) v(order_id, amount)")
        db.execute("CREATE TABLE fct_orders AS SELECT o.order_id, o.amount, 'x' AS discount FROM stg_orders o "
                   "JOIN (VALUES (1), (2), (2)) l(order_id) USING (order_id)")
        got = {comment.split()[0] + comment[2:]: db.execute(query).fetchall()
               for comment, query in queries(read("sql/duckdb.md")).items()}
        self.assertEqual(got["D1 row count"], [(3,)])
        self.assertEqual(got["D2 key is unique"], [(3, 2)])
        self.assertEqual(got["D2 examples of duplicated keys"], [(2, 2)])
        self.assertEqual(got["D4 both directions in one query"], [(1, 0)])
        self.assertEqual([name for name, _ in got["D5 columns and types, in order"]], ["order_id", "amount", "discount"])
        self.assertEqual(got["D8 measure checksum"], [(50.0,)])
        text = read("sql/duckdb.md")
        hashed = re.search(r"`(SELECT bit_xor[^`]+)`", text).group(1)
        self.assertEqual(db.execute(hashed).fetchone()[1], 3)


class GateTest(unittest.TestCase):
    def test_every_runner_is_cross_checked(self):
        for row in re.findall(r"(?m)^\| (?:[1-9]|1[0-2]) \|.*$", read("runners.md")):
            command = row.split(" | ")[-1].strip(" |`")
            with self.subTest(command=command[:40]):
                self.assertTrue(gate._command_words(command))


    def test_a_tool_given_by_its_path(self):
        for cited in ('C:/venv/Scripts/dbt.exe build', '"C:/tools/sqlcmd.EXE" -Q "SELECT 1"', "/usr/local/bin/mysql -e x"):
            with self.subTest(cited=cited):
                self.assertIn(gate._command_words(cited)[0], ("dbt", "sqlcmd", "mysql"))
        self.assertEqual(gate._command_words("echo dbt build"), [])


if __name__ == "__main__":
    unittest.main()
