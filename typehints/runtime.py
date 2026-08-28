"""What type hints do at run time, and what they cost.

Three questions, measured rather than argued:
  1. Are annotations evaluated when the function is defined?
  2. What does reading them back with typing.get_type_hints() cost?
  3. Do they slow the call down?

Run:
    python3 experiments/typehints/runtime.py
"""

import __future__
import sys
import timeit
import typing

WIDTH = 34


def evaluated_at_definition() -> None:
    """Annotations are ordinary expressions unless something defers them."""
    calls = []

    class Probe:
        def __class_getitem__(cls, item):
            calls.append(item)
            return cls

    def annotated(value: Probe[int]) -> None: ...

    print(f"{'annotation expressions evaluated':<{WIDTH}}{len(calls)}")
    print(f"{'__annotations__ type':<{WIDTH}}{type(annotated.__annotations__['value']).__name__}")

    # The same source compiled with PEP 563 deferral turned on.
    deferred: list = []
    source = "def annotated(value: Probe[int]) -> None: ...\n"
    code = compile(source, "<deferred>", "exec", flags=__future__.annotations.compiler_flag)
    ns = {"Probe": type("Probe", (), {"__class_getitem__": classmethod(lambda cls, item: deferred.append(item))})}
    exec(code, ns)
    print(f"{'  with `from __future__ import`':<{WIDTH}}{len(deferred)}")
    print(f"{'  __annotations__ type':<{WIDTH}}{type(ns['annotated'].__annotations__['value']).__name__}")


def readback_cost() -> None:
    source = """
import typing
from dataclasses import dataclass

@dataclass
class Row:
    a: int
    b: str
    c: float
    d: bool
    e: bytes
"""
    ns: dict = {}
    exec(source, ns)
    row = ns["Row"]
    raw = min(timeit.repeat(lambda: row.__annotations__, repeat=5, number=200_000)) / 200_000
    resolved = min(timeit.repeat(lambda: typing.get_type_hints(row), repeat=5, number=20_000)) / 20_000
    print(f"{'__annotations__ read':<{WIDTH}}{raw * 1e9:>8.0f} ns")
    print(f"{'typing.get_type_hints()':<{WIDTH}}{resolved * 1e6:>8.1f} µs")


def call_cost() -> None:
    setup = """
def bare(a, b):
    return a + b

def hinted(a: int, b: int) -> int:
    return a + b
"""
    number = 2_000_000
    bare = min(timeit.repeat("bare(1, 2)", setup=setup, repeat=5, number=number)) / number
    hinted = min(timeit.repeat("hinted(1, 2)", setup=setup, repeat=5, number=number)) / number
    print(f"{'call, no annotations':<{WIDTH}}{bare * 1e9:>8.2f} ns")
    print(f"{'call, annotated':<{WIDTH}}{hinted * 1e9:>8.2f} ns")


def main() -> None:
    print(f"python {sys.version.split()[0]} on {sys.platform}\n")
    evaluated_at_definition()
    print()
    readback_cost()
    print()
    call_cost()


if __name__ == "__main__":
    main()
