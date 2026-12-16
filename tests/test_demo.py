"""The demo project in examples/duckdb-orders: its data, settings, trap and scripts.

The models are also run in SQLite here, so the row counts are checked on every computer. To build them
with dbt as well, set EXHIBIT_DEMO_DBT to a dbt with the duckdb adapter.
"""
import csv
import importlib.util
import io
import os
import re
import shutil
import sqlite3
import subprocess
import unittest
from collections import Counter

from tests.helpers import ROOT, temp_dir

from exhibit_core import config

DEMO = ROOT / "examples" / "duckdb-orders"
ORDERS, CUSTOMERS, ITEMS, PAYMENTS = 1204, 300, 2948, 1226
LATE_ITEMS_VALUE = 1388.00  # the 12 items whose orders aren't in raw_orders yet


def _module(name):
    spec = importlib.util.spec_from_file_location("demo_" + name, str(DEMO / "scripts" / (name + ".py")))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


make_seeds, start = _module("make_seeds"), _module("start")


def _rows(name):
    with open(str(DEMO / "seeds" / name), newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _csv(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode("utf-8")


class SeedsTest(unittest.TestCase):
    def test_the_same_every_time_and_as_committed(self):
        made = make_seeds.generate()
        self.assertEqual(made, make_seeds.generate())
        self.assertEqual(sorted(made), sorted(path.name for path in (DEMO / "seeds").glob("*.csv")))
        for name, rows in made.items():
            self.assertEqual(_csv(rows), (DEMO / "seeds" / name).read_bytes(), name)

    def test_the_orders(self):
        orders = _rows("raw_orders.csv")
        ids = [row["order_id"] for row in orders]
        self.assertEqual((len(orders), len(set(ids))), (ORDERS, ORDERS))
        customers = _rows("raw_customers.csv")
        self.assertEqual(len(customers), CUSTOMERS)
        self.assertEqual(sum(1 for row in customers if not row["email"]), make_seeds.MISSING_EMAILS)

    def test_the_items(self):
        orders = {row["order_id"] for row in _rows("raw_orders.csv")}
        items = _rows("raw_order_items.csv")
        self.assertEqual(len(items), ITEMS)
        per_order = Counter(row["order_id"] for row in items)
        self.assertEqual(len(orders - set(per_order)), make_seeds.EMPTY_ORDERS)
        self.assertLessEqual(max(per_order.values()), 5)
        late = [row for row in items if row["order_id"] not in orders]
        self.assertEqual(len({row["order_id"] for row in late}), make_seeds.LATE_ORDERS)
        self.assertAlmostEqual(sum(int(row["quantity"]) * float(row["unit_price"]) for row in late), LATE_ITEMS_VALUE)

    def test_the_payments(self):
        payments = _rows("raw_payments.csv")
        self.assertEqual(len(payments), PAYMENTS)
        succeeded = Counter(row["order_id"] for row in payments if row["status"] == "succeeded")
        self.assertEqual(set(succeeded.values()), {1})
        self.assertEqual(len(succeeded), ORDERS - make_seeds.EMPTY_ORDERS)
        self.assertEqual(sum(1 for row in payments if row["status"] == "failed"), make_seeds.RETRIED_ORDERS)


class SettingsTest(unittest.TestCase):
    def test_valid_and_strict(self):
        settings, problem = config.settings(DEMO)
        self.assertIsNone(problem)
        self.assertEqual(settings["gate"], {"mode": "block", "max_blocks_per_request": 3})
        rules = config.load(DEMO)["data"]
        self.assertEqual(rules["keys"], {"fct_orders": "order_id"})
        self.assertEqual(rules["reconcile"],
                         [{"model": "fct_orders", "against": "stg_orders", "key": "order_id", "tolerance": 0}])

    def test_the_seeds_keep_their_line_endings(self):
        self.assertIn("*.csv text eol=lf", (DEMO / ".gitattributes").read_text(encoding="utf-8"))


def _tests(schema):
    """{model: {column: [tests]}} from a dbt schema.yml, for the simple layout the demo uses."""
    found, model, column = {}, None, None
    for line in (DEMO / "models" / schema).read_text(encoding="utf-8").splitlines():
        match = re.match(r"\s*- name: (\w+)", line)
        if match and line.startswith("  - "):
            model = match.group(1)
            found[model] = {}
        elif match:
            column = match.group(1)
        elif "tests:" in line:
            found[model][column] = re.findall(r"\w+", line.split(":", 1)[1])
    return found


class TrapTest(unittest.TestCase):
    """The gap the demo is about: nothing in dbt stops fct_orders from having an order twice."""

    def test_no_unique_test_on_the_mart(self):
        self.assertEqual(_tests("marts/schema.yml"), {"fct_orders": {"order_id": ["not_null"]}})

    def test_the_sources_are_tested(self):
        staging = _tests("staging/schema.yml")
        for model, key in (("stg_orders", "order_id"), ("stg_order_items", "order_item_id"),
                           ("stg_payments", "payment_id"), ("stg_customers", "customer_id")):
            self.assertEqual(staging[model][key], ["unique", "not_null"], model)


def _sql(path):
    sql = (DEMO / "models" / path).read_text(encoding="utf-8")
    return re.sub(r"\{\{\s*ref\('(\w+)'\)\s*\}\}", r"\1", sql)


NAIVE = """select o.order_id, i.item_value as total_item_value
from stg_orders o left join stg_order_items i on i.order_id = o.order_id"""
SUMMED_FIRST = """with items as (select order_id, sum(item_value) as total_item_value from stg_order_items group by order_id)
select o.order_id, coalesce(i.total_item_value, 0) as total_item_value
from stg_orders o left join items i on i.order_id = o.order_id"""
PAYMENT = """select o.order_id, p.method from stg_orders o left join stg_payments p on p.order_id = o.order_id"""


class ModelsTest(unittest.TestCase):
    """The models, run in SQLite: the starting build, the mistakes and the right answer."""

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        for name in ("raw_customers", "raw_orders", "raw_order_items", "raw_payments"):
            rows = _rows(name + ".csv")
            columns = list(rows[0])
            self.db.execute("create table %s (%s)" % (name, ", ".join(columns)))
            self.db.executemany("insert into %s values (%s)" % (name, ", ".join("?" * len(columns))),
                                [[row[column] for column in columns] for row in rows])
        for model in ("stg_orders", "stg_order_items", "stg_customers", "stg_payments"):
            self.db.execute("create table %s as %s" % (model, _sql("staging/%s.sql" % model)))

    def count(self, sql):
        return self.db.execute("select count(*), count(distinct order_id) from (%s)" % sql).fetchone()

    def test_the_starting_model_has_each_order_once(self):
        self.assertEqual(self.count(_sql("marts/fct_orders.sql")), (ORDERS, ORDERS))

    def test_joining_the_items_directly_repeats_orders(self):
        rows, orders = self.count(NAIVE)
        self.assertEqual(orders, ORDERS)
        self.assertEqual(rows, ITEMS - 12 + make_seeds.EMPTY_ORDERS)

    def test_summing_first_keeps_each_order_once_but_misses_the_late_items(self):
        self.assertEqual(self.count(SUMMED_FIRST), (ORDERS, ORDERS))
        mart = self.db.execute("select sum(total_item_value) from (%s)" % SUMMED_FIRST).fetchone()[0]
        items = self.db.execute("select sum(item_value) from stg_order_items").fetchone()[0]
        self.assertAlmostEqual(items - mart, LATE_ITEMS_VALUE)

    def test_joining_every_payment_attempt_repeats_orders(self):
        self.assertEqual(self.count(PAYMENT), (ORDERS + make_seeds.RETRIED_ORDERS, ORDERS))
        self.assertEqual(self.count(PAYMENT + " and p.status = 'succeeded'"), (ORDERS, ORDERS))


class StartTest(unittest.TestCase):
    def test_the_line_to_paste(self):
        windows = start.launch_line("C:\\demo", "C:\\exhibit", windows=True)
        self.assertEqual(windows, 'cd "C:\\demo"; $env:PATH = "$PWD\\.venv\\Scripts;$env:PATH"; claude --plugin-dir "C:\\exhibit"')
        posix = start.launch_line("/home/p/demo", None, windows=False)
        self.assertEqual(posix, 'cd "/home/p/demo" && PATH="$PWD/.venv/bin:$PATH" claude')

    def test_refuses_a_folder_in_use(self):
        folder = temp_dir(self)
        (folder / "keep.txt").write_text("mine", encoding="utf-8")
        self.assertIsNotNone(start._problem(folder))

    def test_refuses_a_folder_inside_the_demo(self):
        if start.sys.version_info >= (3, 11):
            self.assertIn("outside the Exhibit repo", start._problem(DEMO / "copy"))

    def test_leaves_out_what_a_run_made(self):
        skipped = start.SKIP(str(DEMO), [".venv", "target", "logs", "dev.duckdb", "dev.duckdb.wal", ".evidence",
                                         "docs", "models", "seeds", "exhibit.yml"])
        self.assertEqual(sorted(skipped), sorted([".venv", "target", "logs", "dev.duckdb", "dev.duckdb.wal",
                                                  ".evidence", "docs"]))

    def test_the_plugin_is_found(self):
        self.assertEqual(start._plugin(), ROOT)


class PagesTest(unittest.TestCase):
    """The demo's pages quote the data, so they must change with it."""

    def read(self, name):
        return (DEMO / name).read_text(encoding="utf-8")

    def test_demo_md_has_the_prompts_and_the_numbers(self):
        text = self.read("DEMO.md")
        for words in ("Add total item value to fct_orders.", "Add the payment method to fct_orders.",
                      "/exhibit:accept", "1,204", "1,250", "1,388.00", "281,059.25", "282,447.25", "CRITERIA.md",
                      "EVIDENCE.md", "q/00-baseline.csv"):
            self.assertIn(words, text)

    def test_the_readme_describes_the_data(self):
        text = self.read("README.md")
        for words in ("1,204 orders", "2,948 order items", "1,226 payment attempts", "300 customers", "start.py",
                      "reset.py --all"):
            self.assertIn(words, text)

    def test_the_main_readme_points_here(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(examples/duckdb-orders/)", text)
        self.assertNotIn("still to come", text)


@unittest.skipUnless(os.environ.get("EXHIBIT_DEMO_DBT"), "set EXHIBIT_DEMO_DBT to a dbt with the duckdb adapter")
class DbtTest(unittest.TestCase):
    """dbt build in a copy of the demo: green with the mistake, which is why the checks matter."""

    def test_build(self):
        folder = temp_dir(self) / "demo"
        shutil.copytree(str(DEMO), str(folder), ignore=start.SKIP)
        dbt = os.environ["EXHIBIT_DEMO_DBT"]
        for sql, rows in ((None, ORDERS), (NAIVE, ITEMS - 12 + make_seeds.EMPTY_ORDERS)):
            if sql:
                (folder / "models" / "marts" / "fct_orders.sql").write_text(
                    sql.replace("stg_orders", "{{ ref('stg_orders') }}").replace(
                        "stg_order_items", "{{ ref('stg_order_items') }}"), encoding="utf-8")
            done = subprocess.run([dbt, "build", "--quiet"], cwd=str(folder), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, universal_newlines=True)
            self.assertEqual(done.returncode, 0, done.stdout)
            count = subprocess.run([dbt, "show", "--inline", "select count(*) as n from {{ ref('fct_orders') }}",
                                    "--output", "json", "--quiet"], cwd=str(folder), stdout=subprocess.PIPE,
                                   universal_newlines=True)
            self.assertIn('"n": %d' % rows, count.stdout)


if __name__ == "__main__":
    unittest.main()
