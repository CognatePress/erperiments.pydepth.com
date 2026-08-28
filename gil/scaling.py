"""Thread scaling for CPU-bound and IO-bound work under the GIL.

Both halves are normalised against their own one-thread row, measured in the
same loop as the rest. The one-thread row is therefore 1.00x by construction —
it is the baseline, not a result.

That is deliberate. An earlier version timed a separate single-threaded run
before the loop and divided by it. The first run of the day came out about 8%
faster than every later one, so a warm-up artefact appeared as a constant 0.92x
in all four CPU rows and read like the cost of handing the lock around. The
scaling shape was right; the number was measuring the wrong thing.

Each row is the best of REPEATS runs for the same reason. A single timing of
this workload moved by about 8% between consecutive runs of the script, which
is larger than any effect worth reporting; taking the minimum discards the runs
that were interrupted rather than averaging them in.

Run:
    python3 experiments/gil/scaling.py
"""

import os
import sys
import threading
import time

ROUNDS = 6_000_000
SLEEP = 0.25
REPEATS = 5


def spin(n: int) -> int:
    total = 0
    for i in range(n):
        total += i
    return total


def run_threads(count: int, target, arg) -> float:
    threads = [threading.Thread(target=target, args=(arg,)) for _ in range(count)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return time.perf_counter() - start


def best_of(count: int, target, arg) -> float:
    return min(run_threads(count, target, arg) for _ in range(REPEATS))


def scale(target, arg) -> None:
    """One row per thread count, each speedup relative to the one-thread row."""
    base = None
    for count in (1, 2, 4, 8):
        wall = best_of(count, target, arg)
        if base is None:
            base = wall
        print(f"{count:<10}{wall:>8.3f}s{base * count / wall:>10.2f}x")


def main() -> None:
    gil = "disabled" if not getattr(sys, "_is_gil_enabled", lambda: True)() else "enabled"
    print(f"python {sys.version.split()[0]} on {sys.platform}, {os.cpu_count()} cores, GIL {gil}")
    print(f"switch interval: {sys.getswitchinterval() * 1000:.0f} ms\n")

    print(f"best of {REPEATS} runs per row\n")
    print(f"CPU-bound: {ROUNDS:,} additions per thread")
    print(f"{'threads':<10}{'wall':>9}{'speedup':>10}")
    scale(spin, ROUNDS)

    print(f"\nIO-bound: {SLEEP}s sleep per thread")
    scale(time.sleep, SLEEP)


if __name__ == "__main__":
    main()
