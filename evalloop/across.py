"""The specialised attribute read, dict class against slotted class, across interpreters.

One process is not enough to establish a gap of under a nanosecond: it moves
with whatever the loader did that time. For every interpreter given on the
command line this starts nine fresh processes, each of which warms a reader of
2,000 unrolled attribute reads for a dict-backed class and for a slotted one and
reports the best call of each. The table prints the median of the nine for each
class, the median of the nine slot-against-dict ratios as "slot is", and the
spread of those nine ratios beside it.

It prints no version banner: the table's own "python" and "build" columns say
which interpreter each row is (ADR-023).

Run:
    python3 experiments/evalloop/across.py [interpreter ...]
"""

import statistics
import subprocess
import sys

PROCESSES = 9

CHILD = """
import sys, sysconfig, timeit
READS = 2000
ROUNDS, CALLS, WARMUP = 5, 200, 10

class Plain:
    def __init__(self):
        self.x = 1

class Slotted:
    __slots__ = ("x",)
    def __init__(self):
        self.x = 1

ns = {}
exec(compile("def read(o):\\n" + "    o.x\\n" * READS, "<reader>", "exec"), ns)
read_plain = ns["read"]
ns = {}
exec(compile("def read(o):\\n" + "    o.x\\n" * READS, "<reader>", "exec"), ns)
read_slot = ns["read"]
plain, slotted = Plain(), Slotted()
for _ in range(WARMUP):
    read_plain(plain)
    read_slot(slotted)

def best(fn, obj):
    out = float("inf")
    for _ in range(CALLS):
        t = timeit.default_timer()
        fn(obj)
        out = min(out, timeit.default_timer() - t)
    return out / READS * 1e9

plain_ns = slot_ns = float("inf")
for _ in range(ROUNDS):  # alternate, so drift hits both sides alike
    plain_ns = min(plain_ns, best(read_plain, plain))
    slot_ns = min(slot_ns, best(read_slot, slotted))
print(sys.version.split()[0], sysconfig.get_platform().split("-")[-1], plain_ns, slot_ns)
"""


def describe(ratio: float) -> str:
    delta = round((ratio - 1) * 100)
    if delta == 0:
        return "level"
    return f"{abs(delta)}% {'slower' if delta > 0 else 'faster'}"


def measure(python: str) -> tuple[str, str, list[float], list[float]]:
    version = build = ""
    dict_ns, slot_ns = [], []
    for _ in range(PROCESSES):
        proc = subprocess.run([python, "-c", CHILD], capture_output=True, text=True, check=True)
        version, build, d, s = proc.stdout.split()
        dict_ns.append(float(d))
        slot_ns.append(float(s))
    return version, build, dict_ns, slot_ns


def main() -> None:
    interpreters = sys.argv[1:] or [sys.executable]
    print(f"median ns per specialised read, {PROCESSES} processes per interpreter\n")
    print(f"{'python':<10}{'build':<14}{'dict':>4}{'slot':>6}   {'slot is':<12}spread over {PROCESSES}")
    for python in interpreters:
        version, build, dict_ns, slot_ns = measure(python)
        ratios = sorted(s / d for s, d in zip(slot_ns, dict_ns))
        dict_med, slot_med = statistics.median(dict_ns), statistics.median(slot_ns)
        print(
            f"{version:<10}{build:<14}{dict_med:>4.2f}{slot_med:>6.2f}   {describe(statistics.median(ratios)):<12}"
            f"{describe(ratios[0])} .. {describe(ratios[-1])}"
        )


if __name__ == "__main__":
    main()
