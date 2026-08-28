"""Per-instance memory for the four ways of holding the same three fields.

Run:
    python3 experiments/objshape/sizes.py
"""

import sys
import tracemalloc
from dataclasses import dataclass

N = 200_000


class Plain:
    def __init__(self, x, y, label):
        self.x = x
        self.y = y
        self.label = label


class Slotted:
    __slots__ = ("x", "y", "label")

    def __init__(self, x, y, label):
        self.x = x
        self.y = y
        self.label = label


@dataclass
class Data:
    x: int
    y: int
    label: str


@dataclass(slots=True)
class SlottedData:
    x: int
    y: int
    label: str


def shallow(obj) -> int:
    """sys.getsizeof plus the instance dict, which getsizeof does not follow."""
    size = sys.getsizeof(obj)
    d = getattr(obj, "__dict__", None)
    if d is not None:
        size += sys.getsizeof(d)
    return size


def peak_for(cls) -> int:
    """Bytes attributable to N instances, list pointers subtracted.

    The field values are small interned ints and one shared str, so nothing
    below is paying for the payload — only for the container the instance is.
    """
    rows = [None] * N  # the list's own storage is allocated before the measurement starts
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    for i in range(N):
        rows[i] = cls(i % 256, (i + 1) % 256, "row")
    after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    assert len(rows) == N
    return after - before


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"{N:,} instances of three fields each\n")
    print(f"{'class':<14}{'getsizeof+dict':>16}{'traced bytes/inst':>20}")
    for cls in (Plain, Slotted, Data, SlottedData):
        one = cls(1, 2, "row")
        print(f"{cls.__name__:<14}{shallow(one):>16}{peak_for(cls) / N:>20.1f}")


if __name__ == "__main__":
    main()
