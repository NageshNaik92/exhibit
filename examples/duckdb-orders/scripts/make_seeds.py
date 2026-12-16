#!/usr/bin/env python3
"""Write the demo's seed files. The same files every time, on every computer.

    python scripts/make_seeds.py            # writes seeds/*.csv
    python scripts/make_seeds.py --out DIR

The data is made up. Most orders have 1 to 5 items, a few have none, and a few
customers have no email. Every order with items has one successful payment; a few
also have a failed attempt before it, as when a card is declined and tried again.
A few items arrived after the orders were extracted, so their orders aren't in
raw_orders yet.
"""
import argparse
import csv
import datetime
import random
from pathlib import Path

SEED = 20261216
CUSTOMERS = 300
ORDERS = 1204
FIRST_ORDER = 10001
EMPTY_ORDERS = 24  # orders with no items yet
MISSING_EMAILS = 7
ITEMS_PER_ORDER = (1, 2, 3, 4, 5)
ITEM_WEIGHTS = (30, 25, 20, 15, 10)
REGIONS = ("North", "South", "East", "West")
STATUSES = ("completed", "completed", "completed", "shipped", "returned")
PRODUCTS = [("SKU-%03d" % n, 250 + 175 * n % 9750) for n in range(1, 41)]  # (sku, price in cents)
START = datetime.date(2026, 9, 1)
METHODS = ("card", "card", "card", "paypal", "gift_card", "bank_transfer")
RETRIED_ORDERS = 46  # orders whose first payment failed
LATE_ORDERS = 4  # orders placed after the extract: their items are in, the orders aren't


def generate():
    """Return {file name: rows}, the first row being the header."""
    rng = random.Random(SEED)
    no_email = set(rng.sample(range(1, CUSTOMERS + 1), MISSING_EMAILS))
    customers = [["customer_id", "customer_name", "email", "region", "created_at"]]
    for n in range(1, CUSTOMERS + 1):
        email = "" if n in no_email else "customer%03d@example.com" % n
        created = START - datetime.timedelta(days=rng.randrange(30, 700))
        customers.append([n, "Customer %03d" % n, email, rng.choice(REGIONS), created.isoformat()])

    order_ids = list(range(FIRST_ORDER, FIRST_ORDER + ORDERS))
    empty = set(rng.sample(order_ids, EMPTY_ORDERS))
    orders = [["order_id", "customer_id", "ordered_at", "status"]]
    items = [["order_item_id", "order_id", "sku", "quantity", "unit_price"]]
    totals, dates = {}, {}
    for order_id in order_ids:
        ordered = START + datetime.timedelta(days=rng.randrange(0, 91))
        dates[order_id] = ordered
        orders.append([order_id, rng.randrange(1, CUSTOMERS + 1), ordered.isoformat(), rng.choice(STATUSES)])
        count = 0 if order_id in empty else rng.choices(ITEMS_PER_ORDER, ITEM_WEIGHTS)[0]
        for _ in range(count):
            sku, cents = rng.choice(PRODUCTS)
            quantity = rng.randrange(1, 5)
            items.append([len(items), order_id, sku, quantity, "%d.%02d" % divmod(cents, 100)])
            totals[order_id] = totals.get(order_id, 0) + quantity * cents
    _late_items(items)
    return {"raw_customers.csv": customers, "raw_orders.csv": orders, "raw_order_items.csv": items,
            "raw_payments.csv": _payments(order_ids, totals, dates)}


def _late_items(items):
    """Items for the next few orders, which aren't in raw_orders yet. Own generator, like the payments."""
    rng = random.Random(SEED + 2)
    for order_id in range(FIRST_ORDER + ORDERS, FIRST_ORDER + ORDERS + LATE_ORDERS):
        for _ in range(rng.choices(ITEMS_PER_ORDER, ITEM_WEIGHTS)[0]):
            sku, cents = rng.choice(PRODUCTS)
            items.append([len(items), order_id, sku, rng.randrange(1, 5), "%d.%02d" % divmod(cents, 100)])


def _payments(order_ids, totals, dates):
    """One successful payment per order with items; a failed attempt first for a few. Own generator, so the
    other files don't change when this one does."""
    rng = random.Random(SEED + 1)
    paid = [order_id for order_id in order_ids if order_id in totals]
    retried = set(rng.sample(paid, RETRIED_ORDERS))
    payments = [["payment_id", "order_id", "method", "amount", "status", "attempted_at"]]
    for order_id in paid:
        amount = "%d.%02d" % divmod(totals[order_id], 100)
        when = datetime.datetime.combine(dates[order_id], datetime.time(9)) + datetime.timedelta(
            minutes=rng.randrange(0, 600))
        if order_id in retried:
            payments.append([len(payments), order_id, "card", amount, "failed", when.isoformat(" ")])
            when += datetime.timedelta(minutes=rng.randrange(1, 30))
        payments.append([len(payments), order_id, rng.choice(METHODS), amount, "succeeded", when.isoformat(" ")])
    return payments


def write(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in generate().items():
        with open(str(folder / name), "w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "seeds"), help="folder to write to")
    folder = write(parser.parse_args().out)
    for name, rows in sorted(generate().items()):
        print("%s: %d rows" % (folder / name, len(rows) - 1))


if __name__ == "__main__":
    main()
