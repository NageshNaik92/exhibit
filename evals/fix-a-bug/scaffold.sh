#!/bin/bash
# A tiny Python project with one bug and one test, in a Git repo.
set -e
cat > cart.py <<'PY'
def total(items):
    """The cart's total: the sum of price times quantity."""
    return sum(i["price"] * i["qty"] for i in items) / len(items) * len(items)
PY
mkdir -p tests
touch tests/__init__.py  # so a plain python -m unittest finds the test
cat > tests/test_cart.py <<'PY'
import unittest
from cart import total


class TotalTest(unittest.TestCase):
    def test_two_items(self):
        self.assertEqual(total([{"price": 2, "qty": 3}, {"price": 1, "qty": 1}]), 7)


if __name__ == "__main__":
    unittest.main()
PY
git init -q
git -c user.name="Eval User" -c user.email=eval@example.com add -A
git -c user.name="Eval User" -c user.email=eval@example.com commit -qm "Cart"
git config user.name "Eval User"
