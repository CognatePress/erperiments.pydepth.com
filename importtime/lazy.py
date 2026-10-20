"""What a PEP 810 `lazy import` defers, and what it hands back at the first read.

Needs an interpreter with the `lazy import` keyword (CPython 3.15 or later).
Every program is generated source, run in its own process, and timed from the
parent, so interpreter start-up is inside each figure. Process noise only ever
adds time, so each figure is the fastest of 15 processes; the bare interpreter's
own spread is printed first so a small number can be judged against it. Every
column is reported minus the bare interpreter's best, which is why a deferred
import can come out slightly negative.

  eager     `import X`
  deferred  `lazy import X`, never read
  touched   `lazy import X`, then the name is read once

Run:
    python3 experiments/importtime/lazy.py [interpreter]
"""

import statistics
import subprocess
import sys
import time

PROCESSES = 15
MODULES = ["json", "logging", "dataclasses", "typing", "asyncio", "unittest"]
ROUNDS, READS = 7, 1_000_000

TAIL = "import sys\nprint(len(sys.modules))\n"

READ_BENCH = """
import time
from itertools import repeat
lazy import json as lazy_name
import json as eager_name
_ = lazy_name  # the first read reifies the proxy
def read_lazy(n):
    for _ in repeat(None, n):
        lazy_name
def read_eager(n):
    for _ in repeat(None, n):
        eager_name
best_lazy = best_eager = float("inf")
for _ in range(%(rounds)d):
    t = time.perf_counter(); read_lazy(%(reads)d); best_lazy = min(best_lazy, time.perf_counter() - t)
    t = time.perf_counter(); read_eager(%(reads)d); best_eager = min(best_eager, time.perf_counter() - t)
print(best_lazy / %(reads)d * 1e9, best_eager / %(reads)d * 1e9)
"""


def run_once(python: str, source: str) -> tuple[float, str]:
    start = time.perf_counter()
    proc = subprocess.run([python, "-c", source], capture_output=True, text=True)
    elapsed = (time.perf_counter() - start) * 1000
    if proc.returncode != 0:
        sys.exit(f"program failed:\n{source}\n{proc.stderr}")
    return elapsed, proc.stdout.strip()


def fastest(python: str, source: str) -> tuple[float, int]:
    """(fastest wall milliseconds of PROCESSES runs, modules resident at exit)."""
    times, modules = [], 0
    for _ in range(PROCESSES):
        elapsed, out = run_once(python, source)
        times.append(elapsed)
        modules = int(out)
    return min(times), modules


def main() -> None:
    python = sys.argv[1] if len(sys.argv) > 1 else sys.executable
    version = subprocess.run(
        [python, "-c", "import sys; print(sys.version.split()[0], sys.platform)"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    probe = subprocess.run([python, "-c", "lazy import json"], capture_output=True, text=True)
    if probe.returncode != 0:
        sys.exit(f"{python} (python {version[0]}) does not accept `lazy import`; PEP 810 needs 3.15 or later")

    print(f"python {version[0]} on {version[1]}")

    bare_times, bare_modules = [], 0
    for _ in range(PROCESSES):
        elapsed, out = run_once(python, TAIL)
        bare_times.append(elapsed)
        bare_modules = int(out)
    bare = min(bare_times)
    print(f"bare interpreter: {bare:.1f} ms, {bare_modules} modules, best of {PROCESSES} processes")
    print(
        f"that baseline across the {PROCESSES}: best {bare:.1f}, "
        f"median {statistics.median(bare_times):.1f}, slowest {max(bare_times):.1f} ms\n"
    )

    print(f"{'module':<18}{'eager':>5}{'deferred':>11}{'touched':>10}  modules eager/deferred")
    eager_ms = {}
    for name in MODULES:
        e_ms, e_mod = fastest(python, f"import {name}\n{TAIL}")
        d_ms, d_mod = fastest(python, f"lazy import {name}\n{TAIL}")
        t_ms, _ = fastest(python, f"lazy import {name}\n_ = {name}\n{TAIL}")
        eager_ms[name] = e_ms - bare
        print(
            f"{name:<14}{e_ms - bare:>7.1f} ms{d_ms - bare:>9.1f} ms{t_ms - bare:>8.1f} ms"
            f"{e_mod - bare_modules:>12} /{d_mod - bare_modules:>4}"
        )

    all_eager_src = "".join(f"import {m}\n" for m in MODULES) + TAIL
    all_ms, all_mod = fastest(python, all_eager_src)
    all_ms -= bare
    all_mod -= bare_modules
    print(f"\nsix lazy imports, k of them read; all six eager is {all_ms:.1f} ms and {all_mod} modules\n")
    print(f"{'k':>3}{'ms':>9}{'modules':>10}  saved against all-eager")
    for k in range(len(MODULES) + 1):
        src = "".join(f"lazy import {m}\n" for m in MODULES)
        src += "".join(f"_ = {m}\n" for m in MODULES[:k]) + TAIL
        k_ms, k_mod = fastest(python, src)
        k_ms -= bare
        saved = (1 - k_ms / all_ms) * 100
        print(f"{k:>3}{k_ms:>7.1f} ms{k_mod - bare_modules:>10}{saved:>20.0f}%")

    out = subprocess.run(
        [python, "-c", READ_BENCH % {"rounds": ROUNDS, "reads": READS}], capture_output=True, text=True, check=True
    ).stdout.split()
    print(
        f"\nns per read of a name after reification: {float(out[0]):.2f} once lazy, {float(out[1]):.2f} always eager "
        f"(best of {ROUNDS} alternating rounds x {READS:,})"
    )


if __name__ == "__main__":
    main()
