"""Attribute read cost: instance dict against slots against a plain tuple.

Run:
    python3 experiments/objshape/access.py
"""

import sys
import timeit

SETUP = """
class Plain:
    def __init__(self):
        self.x = 1

class Slotted:
    __slots__ = ("x",)
    def __init__(self):
        self.x = 1

plain = Plain()
slotted = Slotted()
pair = (1,)
"""

CASES = {
    "instance dict": "plain.x",
    "__slots__": "slotted.x",
    "tuple index": "pair[0]",
}

REPEAT, NUMBER = 7, 2_000_000


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"best of {REPEAT}, {NUMBER:,} reads each\n")
    for label, stmt in CASES.items():
        best = min(timeit.repeat(stmt, setup=SETUP, repeat=REPEAT, number=NUMBER))
        print(f"{label:<16}{best / NUMBER * 1e9:>8.2f} ns")


if __name__ == "__main__":
    main()
