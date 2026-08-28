"""What sys.setswitchinterval() actually changes: latency, not throughput.

One thread spins on pure Python bytecode. Another wakes every millisecond and
records how late it was. The GIL is only released between bytecodes at the
switch interval, so the waiting thread's tail latency tracks that setting.

The spinner's own rate is reported alongside, relative to the 5 ms row. A
shorter interval means more lock handovers and handovers are not free, so the
throughput cost of buying the latency is a measurement rather than an
assumption.

Run:
    python3 experiments/gil/switchinterval.py
"""

import statistics
import sys
import threading
import time

SAMPLES = 400
TARGET_PERIOD = 0.001


BLOCK = 10_000


def spinner(stop: threading.Event, done: list[int]) -> None:
    total = 0
    while not stop.is_set():
        for i in range(BLOCK):
            total += i
        done[0] += 1


def measure() -> tuple[list[float], float]:
    """(lateness of each wake-up in ms, spinner blocks per second)."""
    stop = threading.Event()
    done = [0]
    hog = threading.Thread(target=spinner, args=(stop, done), daemon=True)
    started = time.perf_counter()
    hog.start()
    lateness = []
    try:
        for _ in range(SAMPLES):
            due = time.perf_counter() + TARGET_PERIOD
            time.sleep(TARGET_PERIOD)
            lateness.append((time.perf_counter() - due) * 1000)
    finally:
        stop.set()
        hog.join()
        elapsed = time.perf_counter() - started
    return lateness, done[0] / elapsed


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"one CPU-bound thread, one thread waking every {TARGET_PERIOD * 1000:.0f} ms\n")
    print(f"{'interval':>10}{'median late':>14}{'p95 late':>12}{'max late':>12}{'spin rate':>12}")
    original = sys.getswitchinterval()
    base_rate = None
    try:
        for interval in (0.005, 0.001, 0.0002):
            sys.setswitchinterval(interval)
            late, rate = measure()
            late.sort()
            if base_rate is None:
                base_rate = rate
            print(
                f"{interval * 1000:>8.1f}ms"
                f"{statistics.median(late):>12.2f}ms"
                f"{late[int(len(late) * 0.95)]:>10.2f}ms"
                f"{late[-1]:>10.2f}ms"
                f"{rate / base_rate:>11.2f}x"
            )
    finally:
        sys.setswitchinterval(original)


if __name__ == "__main__":
    main()
