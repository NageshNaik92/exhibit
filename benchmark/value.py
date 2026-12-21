"""Work out what Exhibit is worth from tasks you timed.

    python benchmark/value.py benchmark/timings.csv --pay 50 --overhead 1.4 --tasks-per-month 40

Each row is one task: minutes to test it and write the evidence by hand, minutes to review Exhibit's evidence, Exhibit's extra
cost in dollars, and whether somebody would really have done it by hand (yes or no).
Value per task = share done by hand x (minutes by hand - minutes to review) / 60 x pay x overhead - extra cost
"""
import argparse
import csv
import statistics
import sys

COLUMNS = ["task", "minutes_by_hand", "minutes_to_review", "extra_cost", "would_be_done_by_hand"]
ENOUGH = 5


def value(rows, pay, overhead):
    """Return the numbers for a list of timed tasks."""
    share = sum(row["would_be_done_by_hand"].strip().lower() in ("yes", "y", "true", "1") for row in rows) / len(rows)
    by_hand = statistics.mean(float(row["minutes_by_hand"]) for row in rows)
    review = statistics.mean(float(row["minutes_to_review"]) for row in rows)
    cost = statistics.mean(float(row["extra_cost"]) for row in rows)
    hourly = pay * overhead
    return {"share": share, "by_hand": by_hand, "review": review, "cost": cost,
            "per_task": share * (by_hand - review) / 60 * hourly - cost,
            "break_even": cost / hourly * 60 / share if share and hourly else None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("timings")
    parser.add_argument("--pay", type=float, required=True, help="hourly pay of the person who would test")
    parser.add_argument("--overhead", type=float, default=1.4, help="pay times this is what the hour costs the employer")
    parser.add_argument("--tasks-per-month", type=float, default=0)
    args = parser.parse_args(argv)
    with open(args.timings, encoding="utf-8-sig", newline="") as file:
        rows = [row for row in csv.DictReader(file) if (row.get("task") or "").strip()]
    if not rows:
        print("No timed tasks in %s yet. Columns: %s" % (args.timings, ", ".join(COLUMNS)), file=sys.stderr)
        return 1
    try:
        found = value(rows, args.pay, args.overhead)
    except (KeyError, ValueError, AttributeError, TypeError) as error:
        print("Can't read %s (%s). Each task needs: %s" % (args.timings, error, ", ".join(COLUMNS)), file=sys.stderr)
        return 1
    print("%d tasks: %.0f minutes by hand, %.0f to review, $%.2f extra cost, %.0f%% would be done by hand" % (
        len(rows), found["by_hand"], found["review"], found["cost"], found["share"] * 100))
    print("Value per task: $%.2f" % found["per_task"])
    if found["break_even"] is not None:
        print("Breaks even at %.1f minutes saved per task" % found["break_even"])
    if args.tasks_per_month:
        print("Value per month: $%.0f" % (found["per_task"] * args.tasks_per_month))
    if len(rows) < ENOUGH:
        print("Only %d timed: time at least %d before you quote this." % (len(rows), ENOUGH))
    return 0


if __name__ == "__main__":
    sys.exit(main())
