"""Six containers for the same three fields, on two axes, across interpreters.

Bytes per instance come from a tracemalloc delta over 200,000 instances (not
from getsizeof, which does not follow the instance dict). Read cost is one
attribute or item read in a timeit loop, best of 7 x 1,000,000 inside each
process, then the median, slowest and fastest of nine processes per interpreter.
The last table is the field-count cliff: bytes per instance of a dict-based
class as it grows, and of a slotted one for comparison.

The interpreter running the script is measured first; every path given on the
command line is measured after it. Set CONTAINERS_CLIFF_INSTANCES to use fewer
instances for the cliff table where memory is capped (a 40-field instance past
the cliff is about 1.9 KB, so 200,000 of them are close to 400 MB).

Run:
    python3 experiments/objshape/containers.py [interpreter ...]
"""

import dis
import os
import statistics
import subprocess
import sys
import sysconfig
import timeit
import tracemalloc
from dataclasses import dataclass
from typing import NamedTuple, TypedDict

N = 200_000
PROCESSES = 9
REPEAT, NUMBER = 7, 1_000_000
FIELD_COUNTS = [3, 10, 20, 28, 29, 30, 31, 40]
CLIFF_N = int(os.environ.get("CONTAINERS_CLIFF_INSTANCES", N))


class Plain:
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


class Named(NamedTuple):
    x: int
    y: int
    label: str


class Typed(TypedDict):
    x: int
    y: int
    label: str


def make_tuple(x, y, label):
    return (x, y, label)


# name -> (factory, statement that reads the middle field of a global `obj`, the read described when it is not an attribute)
CONTAINERS = {
    "plain class": (Plain, "obj.y", None),
    "dataclass": (Data, "obj.y", None),
    "dataclass(slots)": (SlottedData, "obj.y", None),
    "NamedTuple": (Named, "obj.y", None),
    "TypedDict": (Typed, "obj['y']", "obj['y']"),
    "tuple": (make_tuple, "obj[1]", "obj[1]"),
}


def build_kwargs(factory, i):
    values = (i % 256, (i + 1) % 256, "row")
    if factory is Typed:
        return factory(x=values[0], y=values[1], label=values[2])
    return factory(*values)


def bytes_per_instance(factory) -> float:
    rows = [None] * N  # the list's own storage exists before the measurement starts
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    for i in range(N):
        rows[i] = build_kwargs(factory, i)
    after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    assert len(rows) == N
    return (after - before) / N


def opcode_for_read(factory) -> str:
    """The instruction a warmed `obj.y` runs as, as `dis` reports it with adaptive=True."""
    namespace: dict = {}
    exec("def read(obj):\n    obj.y\n", namespace)
    read = namespace["read"]
    obj = build_kwargs(factory, 1)
    for _ in range(16):
        read(obj)
    try:
        instructions = dis.get_instructions(read, adaptive=True)
    except TypeError:
        instructions = dis.get_instructions(read)
    return next(i.opname for i in instructions if i.opname.startswith("LOAD_ATTR"))


def build_label() -> str:
    return sysconfig.get_platform().split("-")[-1]


def read_ns_all() -> list[float]:
    """Child mode: best ns per read of each container, in CONTAINERS order."""
    out = []
    for factory, stmt, _ in CONTAINERS.values():
        timer = timeit.Timer(stmt, globals={"obj": build_kwargs(factory, 1)})
        out.append(min(timer.repeat(repeat=REPEAT, number=NUMBER)) / NUMBER * 1e9)
    return out


def cliff_bytes(fields: int, slotted: bool) -> int:
    names = [f"f{i}" for i in range(fields)]
    head = f"    __slots__ = {tuple(names)!r}\n" if slotted else ""
    body = "".join(f"        self.{n} = {i % 256}\n" for i, n in enumerate(names))
    namespace: dict = {}
    exec(f"class C:\n{head}    def __init__(self):\n{body}", namespace)
    cls = namespace["C"]
    rows = [None] * CLIFF_N
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    for i in range(CLIFF_N):
        rows[i] = cls()
    after = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    assert len(rows) == CLIFF_N
    return round((after - before) / CLIFF_N)


def child(mode: str) -> None:
    print(sys.version.split()[0], build_label())
    if mode == "read":
        print(*read_ns_all())
    elif mode == "cliff":
        print(*(cliff_bytes(n, False) for n in FIELD_COUNTS))
        print(*(cliff_bytes(n, True) for n in FIELD_COUNTS))
    else:
        sys.exit(f"unknown child mode {mode!r}")


def run_child(python: str, mode: str) -> tuple[str, str, list[list[float]]]:
    proc = subprocess.run(
        [python, os.path.abspath(__file__), "--child", mode], capture_output=True, text=True, check=True
    )
    lines = proc.stdout.strip().splitlines()
    version, build = lines[0].split()
    return version, build, [[float(x) for x in line.split()] for line in lines[1:]]


def main() -> None:
    interpreters = [sys.executable] + sys.argv[1:]

    print(f"python {sys.version.split()[0]} on {sys.platform} ({build_label()})")
    print(f"{N:,} instances of three fields each\n")
    print(f"{'container':<22}{'bytes/inst':>10}   read is")
    for name, (factory, _stmt, described) in CONTAINERS.items():
        print(f"{name:<22}{bytes_per_instance(factory):>10.1f}   {described or opcode_for_read(factory)}")

    print(f"\nns per read, {PROCESSES} processes per interpreter, best of {REPEAT} x {NUMBER:,} in each")
    for python in interpreters:
        samples = []
        version = build = ""
        for _ in range(PROCESSES):
            version, build, rows = run_child(python, "read")
            samples.append(rows[0])
        medians = [statistics.median(col) for col in zip(*samples)]
        print(f"\npython {version} ({build})")
        print(f"  {'container':<22}{'median':>6}{'slowest':>9}{'fastest':>9}{'vs plain class':>16}")
        for i, name in enumerate(CONTAINERS):
            col = [row[i] for row in samples]
            print(
                f"  {name:<22}{medians[i]:>6.2f}{max(col):>9.2f}{min(col):>9.2f}{medians[i] / medians[0]:>13.2f}x"
            )

    print(f"\nthe field-count cliff, bytes per instance, {CLIFF_N:,} instances each\n")
    print(f"{'fields':<24}" + "".join(f"{n:>9}" for n in FIELD_COUNTS))
    slotted_row = ""
    for index, python in enumerate(interpreters):
        version, _build, rows = run_child(python, "cliff")
        print(f"{'dict-based, ' + version:<24}" + "".join(f"{int(v):>9}" for v in rows[0]))
        if index == 0:
            slotted_row = f"{'__slots__, ' + version:<24}" + "".join(f"{int(v):>9}" for v in rows[1])
    print(slotted_row)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        child(sys.argv[2])
    else:
        main()
