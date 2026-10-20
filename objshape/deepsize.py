"""Four ways to ask how big a row is, and what asking costs.

A three-field class, 200,000 instances, measured twice: once where every row
points at the same label string, once where each row owns a label nothing else
references. Every measurement runs in its own process so that none of them sees
the dictionaries another one materialised.

  sys.getsizeof(row)         the shallow size of the instance
  + getsizeof(__dict__)      the usual correction, taken on the first instance
  recursive walk             getsizeof of everything reachable, once per row
  recursive walk, deduped    the same walk with one identity set across all rows
  tracemalloc                bytes allocated by building the rows
  RSS growth                 ru_maxrss before against after (a peak; nothing is freed)

The shared column points every row at one 3-character string; the distinct column
gives each row its own 16-character ASCII label, 57 bytes by sys.getsizeof.

With --details the script prints three more things after that table: the instance
dict's reported size as the class makes more instances (one process, one class,
asked at 1, 2, 3, 10, 26, 50 and 200,000), what asking for row.__dict__ on every
row costs, and `row.__sizeof__()` beside `sys.getsizeof(row)`.

Run:
    python3 experiments/objshape/deepsize.py [--details]
"""

import os
import resource
import subprocess
import sys
import tracemalloc

N = 200_000
CHECKPOINTS = [1, 2, 3, 10, 26, 50, N]


class Row:
    def __init__(self, x, y, label):
        self.x = x
        self.y = y
        self.label = label


SHARED_LABEL = "row"


def label_for(i: int, mode: str) -> str:
    if mode == "shared":
        return SHARED_LABEL
    return f"row-label-{i:06d}"  # a new 16-character str per row (57 bytes), referenced by that row only


def build(mode: str, count: int = N) -> list:
    rows = [None] * count  # the list's own storage exists before any measurement starts
    for i in range(count):
        rows[i] = Row(i % 256, (i + 1) % 256, label_for(i, mode))
    return rows


def walk(obj, seen: set | None = None) -> int:
    """Everything reachable through instance dicts and dicts, counted by sys.getsizeof."""
    if seen is not None:
        if id(obj) in seen:
            return 0
        seen.add(id(obj))
    size = sys.getsizeof(obj)
    if isinstance(obj, dict):
        for key, value in obj.items():
            size += walk(key, seen) + walk(value, seen)
    elif hasattr(obj, "__dict__"):
        size += walk(obj.__dict__, seen)
    return size


def rss_bytes() -> int:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024  # bytes on macOS, KiB elsewhere


# ---- one measurement per child process ---------------------------------------------------------


def measure(kind: str, mode: str) -> float:
    if kind == "getsizeof":
        return float(sys.getsizeof(Row(1, 2, label_for(0, mode))))
    if kind == "plus_dict":
        row = Row(1, 2, label_for(0, mode))  # the first instance the class ever builds
        return float(sys.getsizeof(row) + sys.getsizeof(row.__dict__))
    if kind == "walk":
        rows = build(mode)
        return sum(walk(row) for row in rows) / N
    if kind == "walk_deduped":
        rows = build(mode)
        seen: set = set()
        return sum(walk(row, seen) for row in rows) / N
    if kind == "tracemalloc":
        rows = [None] * N
        tracemalloc.start()
        before = tracemalloc.get_traced_memory()[0]
        for i in range(N):
            rows[i] = Row(i % 256, (i + 1) % 256, label_for(i, mode))
        after = tracemalloc.get_traced_memory()[0]
        tracemalloc.stop()
        return (after - before) / N
    if kind == "rss":
        rows = [None] * N
        before = rss_bytes()
        for i in range(N):
            rows[i] = Row(i % 256, (i + 1) % 256, label_for(i, mode))
        return (rss_bytes() - before) / N
    raise SystemExit(f"unknown measurement {kind!r}")


def dict_size_by_count() -> list[int]:
    rows = []
    sizes = []
    for target in CHECKPOINTS:
        while len(rows) < target:
            i = len(rows)
            rows.append(Row(i % 256, (i + 1) % 256, SHARED_LABEL))
        sizes.append(sys.getsizeof(rows[-1].__dict__))
    return sizes


def reading_dict_cost() -> tuple[float, float]:
    rows = [None] * N
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    for i in range(N):
        rows[i] = Row(i % 256, (i + 1) % 256, SHARED_LABEL)
    built = tracemalloc.get_traced_memory()[0]
    for row in rows:
        row.__dict__  # asking for the dict is what materialises it
    asked = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return (built - before) / N, (asked - before) / N


def child(args: list[str]) -> None:
    if args[0] == "by_count":
        print(*dict_size_by_count())
    elif args[0] == "reading":
        print(*reading_dict_cost())
    else:
        print(measure(args[0], args[1]))


# ---- parent ------------------------------------------------------------------------------------


def run_child(*args: str) -> list[float]:
    proc = subprocess.run(
        [sys.executable, os.path.abspath(__file__), "--child", *args], capture_output=True, text=True, check=True
    )
    return [float(x) for x in proc.stdout.split()]


def main() -> None:
    details = "--details" in sys.argv[1:]
    print(f"python {sys.version.split(' [')[0].replace(chr(10), ' ')} on {sys.platform}")
    print(f"{N:,} rows of three fields, one measurement per process\n")

    print(f"{'bytes per row':<29}{'shared label':>12}{'distinct labels':>18}")
    rows = [
        ("sys.getsizeof(row)", "getsizeof"),
        ("  + getsizeof(__dict__)", "plus_dict"),
        ("recursive walk", "walk"),
        ("recursive walk, deduped", "walk_deduped"),
        ("tracemalloc", "tracemalloc"),
        ("RSS growth", "rss"),
    ]
    for label, kind in rows:
        shared = run_child(kind, "shared")[0]
        distinct = run_child(kind, "distinct")[0]
        print(f"{label:<29}{shared:>12.1f}{distinct:>18.1f}")

    if not details:
        return

    print("\ngetsizeof(row.__dict__), by how many instances of the class exist")
    for count, size in zip(CHECKPOINTS, run_child("by_count")):
        print(f"{count:>9,} instances {int(size):>7}")

    before, after = run_child("reading")
    print(
        f"\nreading row.__dict__ on every row: {before:.1f} -> {after:.1f} bytes/row "
        f"({(after - before) * N / 1e6:.1f} MB to ask the question)"
    )
    probe = Row(1, 2, "row")
    print(f"\nrow.__sizeof__(), sys.getsizeof(row): ({probe.__sizeof__()}, {sys.getsizeof(probe)})")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        child(sys.argv[2:])
    else:
        main()
