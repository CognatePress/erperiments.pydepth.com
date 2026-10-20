"""Which stage of an import the time is in.

Wraps the leaf stages of the import system in a fresh interpreter and times a
single `import asyncio`:

  path search   PathFinder.find_spec            (a directory scan per sys.path entry)
  file reads    FileLoader.get_data             (reading the .pyc or the source)
  unmarshal     _bootstrap_external._compile_bytecode
  module bodies everything else inside the import: the code being imported

The total is a perf_counter around the import statement; the module bodies are
the remainder of that total, computed per process before the median is taken.
The wrappers add a little overhead of their own, charged to the stage they wrap.

Run:
    python3 experiments/importtime/phases.py
"""

import statistics
import subprocess
import sys

RUNS = 9

CHILD = """
import sys, time
ext = sys.modules["_frozen_importlib_external"]
clock = time.perf_counter
acc = {"search": 0.0, "read": 0.0, "unmarshal": 0.0}
calls = {"search": 0, "read": 0}

orig_find_spec = ext.PathFinder.find_spec.__func__
def find_spec(cls, *args, **kwargs):
    t = clock()
    try:
        return orig_find_spec(cls, *args, **kwargs)
    finally:
        acc["search"] += clock() - t
        calls["search"] += 1
ext.PathFinder.find_spec = classmethod(find_spec)

orig_get_data = ext.FileLoader.get_data
def get_data(self, path):
    t = clock()
    try:
        return orig_get_data(self, path)
    finally:
        acc["read"] += clock() - t
        calls["read"] += 1
ext.FileLoader.get_data = get_data

orig_compile = ext._compile_bytecode
def compile_bytecode(*args, **kwargs):
    t = clock()
    try:
        return orig_compile(*args, **kwargs)
    finally:
        acc["unmarshal"] += clock() - t
ext._compile_bytecode = compile_bytecode

start = clock()
import asyncio
total = clock() - start
print(total, acc["search"], acc["read"], acc["unmarshal"], calls["search"], calls["read"])
"""


def one_run() -> tuple[float, ...]:
    proc = subprocess.run([sys.executable, "-c", CHILD], capture_output=True, text=True, check=True)
    total, search, read, unmarshal, n_search, n_read = (float(x) for x in proc.stdout.split())
    bodies = total - search - read - unmarshal
    return total, search, read, unmarshal, bodies, n_search, n_read


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"one `import asyncio` per process, median of {RUNS}, warm filesystem cache\n")
    one_run()  # warm the filesystem cache and the .pyc files; result discarded
    runs = [one_run() for _ in range(RUNS)]
    med = [statistics.median(r[i] for r in runs) for i in range(7)]
    total, search, read, unmarshal, bodies = (m * 1000 for m in med[:5])
    n_search, n_read = int(med[5]), int(med[6])
    print(f"{'stage':<17}{'ms':>7}{'share':>9}{'calls':>8}")
    for label, value, calls in (
        ("path search", search, n_search),
        ("file reads", read, n_read),
        ("unmarshal", unmarshal, None),
        ("module bodies", bodies, None),
    ):
        cell = f"{calls:>8}" if calls is not None else ""
        print(f"{label:<17}{value:>7.2f}{value / total * 100:>8.1f}%{cell}")
    print(f"{'total':<17}{total:>7.2f}{100.0:>8.1f}%")


if __name__ == "__main__":
    main()
