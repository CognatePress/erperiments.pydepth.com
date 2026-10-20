"""Who gets charged for an import: the same work, attributed three ways.

`-X importtime` reports a cumulative time per import statement, and a module
that is already in sys.modules costs nothing to import again. So the number
printed beside a module name depends on what ran before it. Three controls:

  1. the same two imports in both orders (the totals match, the split moves),
  2. `import asyncio` after different sets of already-resident modules,
  3. a generated package where two siblings share one expensive subtree.

Every figure is the median of fresh processes on a warm filesystem cache.

Run:
    python3 experiments/importtime/attribution.py
"""

import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

RUNS = 9

PAIRS = [
    ("asyncio", "logging"),
    ("logging", "asyncio"),
    ("unittest", "typing"),
    ("typing", "unittest"),
    ("dataclasses", "typing"),
    ("typing", "dataclasses"),
]

# (label, modules imported first, then `import asyncio`)
RESIDENT = [
    ("nothing", []),
    ("logging", ["logging"]),
    ("typing", ["typing"]),
    ("logging, typing", ["logging", "typing"]),
    ("logging, typing, re, functools", ["logging", "typing", "re", "functools"]),
]

SHARED_BODY = (
    "import re\n"
    "PATTERNS = [re.compile(rf'(?:foo{i}|bar{i})+baz{i}[a-z]{{2,5}}') for i in range(400)]\n"
)


def run_importtime(code: str, env: dict | None = None) -> tuple[list[tuple[str, int, int, int]], str]:
    """Rows of (module, depth, self microseconds, cumulative microseconds) plus stdout."""
    proc = subprocess.run(
        [sys.executable, "-X", "importtime", "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    rows = []
    for line in proc.stderr.splitlines():
        if not line.startswith("import time:"):
            continue
        parts = line.split("|")
        if len(parts) != 3:
            continue
        try:
            self_us = int(parts[0].split(":", 1)[1])
            cumulative = int(parts[1])
        except ValueError:  # the header line
            continue
        name = parts[2]
        depth = (len(name) - len(name.lstrip()) - 1) // 2
        rows.append((name.strip(), depth, self_us, cumulative))
    return rows, proc.stdout


def top_level(rows, name: str) -> int | None:
    """Cumulative microseconds of a top-level import line, or None if it never ran at depth 0."""
    for module, depth, _self_us, cumulative in rows:
        if module == name and depth == 0:
            return cumulative
    return None


def ms(us: float) -> str:
    return f"{us / 1000:.1f}"


def swapped() -> None:
    print("the same two imports, swapped\n")
    print(f"{'program':<29}{'first':>7}{'second':>12}{'total':>11}")
    for index, (first, second) in enumerate(PAIRS):
        if index and index % 2 == 0:
            print()
        firsts, seconds, totals = [], [], []
        for _ in range(RUNS):
            rows, _ = run_importtime(f"import {first}; import {second}")
            a = top_level(rows, first)
            b = top_level(rows, second)
            firsts.append(a or 0)
            seconds.append(b)
            totals.append((a or 0) + (b or 0))
        second_cell = (
            "(nested)" if all(s is None for s in seconds) else ms(statistics.median(s or 0 for s in seconds)) + " ms"
        )
        print(
            f"{'import ' + first + ', ' + second:<29}{ms(statistics.median(firsts)) + ' ms':>7}"
            f"{second_cell:>12}{ms(statistics.median(totals)) + ' ms':>11}"
        )


def resident() -> None:
    print("\nwhat `import asyncio` is charged, given what is already resident\n")
    print(f"{'already imported':<37}{'charged':>7}{'modules added':>16}")
    for label, mods in RESIDENT:
        prefix = "".join(f"import {m}; " for m in mods)
        code = f"import sys; {prefix}before = len(sys.modules); import asyncio; print(before, len(sys.modules))"
        charged, added = [], []
        for _ in range(RUNS):
            rows, out = run_importtime(code)
            before, after = (int(x) for x in out.split())
            charged.append(top_level(rows, "asyncio") or 0)
            added.append(after - before)
        print(f"{label:<37}{ms(statistics.median(charged)) + ' ms':>7}{int(statistics.median(added)):>16}")
    out = subprocess.run(
        [sys.executable, "-c", "import sys; print(len(sys.modules))"], capture_output=True, text=True, check=True
    ).stdout.strip()
    print(f"\n(the bare interpreter holds {out} modules)")


def shared_subtree() -> None:
    print("\na generated package with one shared subtree\n")
    print(f"{'program':<30}{'alpha':>6}{'beta':>10}{'shared self':>14}")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "shared.py").write_text(SHARED_BODY)
        (root / "alpha.py").write_text("import shared\n")
        (root / "beta.py").write_text("import shared\n")
        env = dict(os.environ, PYTHONPATH=tmp)
        run_importtime("import alpha, beta", env)  # writes the .pyc files, result discarded
        for order in (("alpha", "beta"), ("beta", "alpha")):
            cum = {"alpha": [], "beta": []}
            shared_self = []
            for _ in range(RUNS):
                rows, _ = run_importtime(f"import {order[0]}, {order[1]}", env)
                for name in cum:
                    cum[name].append(top_level(rows, name) or 0)
                shared_self.append(next(s for m, _d, s, _c in rows if m == "shared"))
            print(
                f"{'import ' + ', '.join(order):<30}"
                f"{ms(statistics.median(cum['alpha'])) + ' ms':>6}{ms(statistics.median(cum['beta'])) + ' ms':>10}"
                f"{ms(statistics.median(shared_self)) + ' ms':>14}"
            )


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"median of {RUNS} processes each, warm filesystem cache\n")
    swapped()
    resident()
    shared_subtree()


if __name__ == "__main__":
    main()
