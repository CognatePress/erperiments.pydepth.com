"""ADR-013 banner for the sandbox smoke scripts.

A reproduction that is pasted into an entry must be self-contained, so it
carries these lines inline instead of importing this module:

    import platform, sys
    gil = "GIL disabled" if hasattr(sys, "_is_gil_enabled") and not sys._is_gil_enabled() else "GIL enabled"
    print(f"{platform.python_implementation()} {platform.python_version()} ({gil}), {platform.system()} {platform.machine()}")

The first line of a reproduction's output must match that shape;
sandbox/run.sh exits non-zero when it does not. A reproduction that imports a
framework prints the installed version on the lines after the banner (see
packages.py).
"""

import platform
import sys


def banner():
    gil = "GIL enabled"
    if hasattr(sys, "_is_gil_enabled") and not sys._is_gil_enabled():
        gil = "GIL disabled"
    print(f"{platform.python_implementation()} {platform.python_version()} ({gil}), {platform.system()} {platform.machine()}")
