"""What an `async def` call costs against a plain one.

Four shapes of the same trivial function: a direct call, an awaited coroutine
that never suspends, an awaited coroutine wrapped in a Task, and a Task that
actually yields to the event loop once.

Run:
    python3 experiments/asynccost/calls.py
"""

import asyncio
import sys
import time

N = 200_000


def sync_add(a: int, b: int) -> int:
    return a + b


async def async_add(a: int, b: int) -> int:
    return a + b


def bench_sync() -> float:
    start = time.perf_counter()
    for i in range(N):
        sync_add(i, 1)
    return time.perf_counter() - start


async def bench_await() -> float:
    start = time.perf_counter()
    for i in range(N):
        await async_add(i, 1)
    return time.perf_counter() - start


async def bench_task() -> float:
    start = time.perf_counter()
    for i in range(N):
        await asyncio.ensure_future(async_add(i, 1))
    return time.perf_counter() - start


async def bench_sleep0() -> float:
    start = time.perf_counter()
    for _ in range(N):
        await asyncio.sleep(0)
    return time.perf_counter() - start


async def bench_gather() -> float:
    """How Tasks are actually used: many in flight, one trip through the loop."""
    batch = 1_000
    start = time.perf_counter()
    for _ in range(N // batch):
        await asyncio.gather(*(async_add(i, 1) for i in range(batch)))
    return time.perf_counter() - start


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}")
    print(f"{N:,} iterations each\n")
    results = {
        "plain call": bench_sync(),
        "await coroutine": asyncio.run(bench_await()),
        "await Task": asyncio.run(bench_task()),
        "await sleep(0)": asyncio.run(bench_sleep0()),
        "gather, 1000 wide": asyncio.run(bench_gather()),
    }
    base = results["plain call"]
    print(f"{'shape':<18}{'per op':>10}{'vs plain':>11}")
    for label, total in results.items():
        print(f"{label:<18}{total / N * 1e9:>7.0f} ns{total / base:>10.1f}x")

    coro = async_add(1, 2)
    print(f"\ncoroutine object: {sys.getsizeof(coro)} bytes")
    coro.close()


if __name__ == "__main__":
    main()
