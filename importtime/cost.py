"""What one import costs, and where the time actually goes.

Runs each import in a fresh interpreter under `-X importtime` and reports the
cumulative microseconds plus how many modules ended up in sys.modules.

Run:
    python3 experiments/importtime/cost.py
"""

import subprocess
import sys

MODULES = ["json", "logging", "dataclasses", "typing", "asyncio", "email", "unittest"]


def measure(module: str) -> tuple[int, int]:
    """(cumulative microseconds for `module`, modules resident afterwards)."""
    proc = subprocess.run(
        [sys.executable, "-X", "importtime", "-c", f"import {module}, sys; print(len(sys.modules))"],
        capture_output=True,
        text=True,
        check=True,
    )
    resident = int(proc.stdout.strip())
    cumulative = 0
    for line in proc.stderr.splitlines():
        if not line.startswith("import time:"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3 and parts[2] == module:
            cumulative = int(parts[1])
    return cumulative, resident


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    baseline = subprocess.run(
        [sys.executable, "-c", "import sys; print(len(sys.modules))"],
        capture_output=True,
        text=True,
        check=True,
    )
    base = int(baseline.stdout.strip())
    print(f"bare interpreter: {base} modules in sys.modules\n")
    print(f"{'import':<14}{'cumulative':>12}{'modules':>10}")
    for module in MODULES:
        cumulative, resident = measure(module)
        print(f"{module:<14}{cumulative / 1000:>9.1f} ms{resident - base:>10}")


if __name__ == "__main__":
    main()
