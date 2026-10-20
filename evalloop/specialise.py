"""What LOAD_ATTR becomes for a dict-backed and a slotted attribute read.

Three things, all on the interpreter running the script:

  1. which opcode the interpreter rewrites LOAD_ATTR into, and on which
     execution of the instruction it does it (`dis` with adaptive=True),
  2. what a read costs before and after that rewrite,
  3. the same read as a global read inside a timeit loop: the objects live in
     a namespace handed to timeit as `globals`, and the statement names them,
     so each iteration is a LOAD_GLOBAL followed by the LOAD_ATTR.

Specialisation state lives on the code object, not on the function, so every
cold trial compiles the reader again; a function built from a code object that
has already run would start out specialised.

Run:
    python3 experiments/evalloop/specialise.py
"""

import dis
import statistics
import sys
import sysconfig
import timeit

READS = 2_000
COLD, WARM = 200, 400
WARMUP_CALLS = 10
LOOP_REPEAT, LOOP_NUMBER = 7, 1_000_000


class Plain:
    def __init__(self):
        self.x = 1


class Slotted:
    __slots__ = ("x",)

    def __init__(self):
        self.x = 1


# Executed once into a namespace that timeit receives as `globals`, so the loop
# statements below read `plain` and `slotted` as globals, not as locals.
LOOP_SETUP = """
class Plain:
    def __init__(self):
        self.x = 1

class Slotted:
    __slots__ = ("x",)
    def __init__(self):
        self.x = 1

plain = Plain()
slotted = Slotted()
"""

LOOP_CASES = {"Plain": "plain.x", "Slotted": "slotted.x"}

READER_SOURCE = "def read(o):\n" + "    o.x\n" * READS


def fresh_reader():
    """A reader with its own code object, so its instructions start out unspecialised."""
    namespace: dict = {}
    exec(compile(READER_SOURCE, "<reader>", "exec"), namespace)
    return namespace["read"]


def first_load_attr(fn) -> str:
    try:
        instructions = dis.get_instructions(fn, adaptive=True)
    except TypeError:  # before 3.11 dis has no adaptive mode, and nothing is rewritten
        instructions = dis.get_instructions(fn)
    for ins in instructions:
        if ins.opname.startswith("LOAD_ATTR"):
            return ins.opname
    raise RuntimeError("no LOAD_ATTR in the reader")


def execution_that_specialises(cls, limit: int = 12) -> str:
    obj = cls()
    fn = fresh_reader()
    for call in range(1, limit + 1):
        fn(obj)
        op = first_load_attr(fn)
        if op != "LOAD_ATTR":
            return f"LOAD_ATTR -> {op}".ljust(39) + f"on execution {call}"
    return "LOAD_ATTR".ljust(39) + f"never, in {limit} executions"


def cold_samples(cls) -> list[float]:
    """ns per read on the first call of a freshly compiled reader."""
    obj = cls()
    out = []
    for _ in range(COLD):
        fn = fresh_reader()
        start = timeit.default_timer()
        fn(obj)
        out.append((timeit.default_timer() - start) / READS * 1e9)
    return out


def warm_samples(cls) -> list[float]:
    """ns per read on repeated calls of one reader that has already specialised."""
    obj = cls()
    fn = fresh_reader()
    for _ in range(WARMUP_CALLS):
        fn(obj)
    out = []
    for _ in range(WARM):
        start = timeit.default_timer()
        fn(obj)
        out.append((timeit.default_timer() - start) / READS * 1e9)
    return out


def main() -> None:
    build = sysconfig.get_platform().split("-")[-1]
    print(f"python {sys.version.split()[0]} on {sys.platform} ({build})")
    print(f"{READS:,} reads per call, {COLD} cold and {WARM} warm calls per class\n")

    print("what LOAD_ATTR becomes")
    for cls in (Plain, Slotted):
        print(f"  {cls.__name__:<10}{execution_that_specialises(cls)}")

    print(f"\n{'read cost':<28}{'best':>4}{'median':>9}")
    for cls in (Plain, Slotted):
        for label, samples in (("unspecialised", cold_samples(cls)), ("specialised", warm_samples(cls))):
            print(f"  {cls.__name__ + ' ' + label:<25}{min(samples):>5.2f}{statistics.median(samples):>9.2f}")

    loop_globals: dict = {}
    exec(LOOP_SETUP, loop_globals)
    print(f"\n{'same read in a loop':<28}{'best':>4}")
    for label, stmt in LOOP_CASES.items():
        best = min(timeit.repeat(stmt, globals=loop_globals, repeat=LOOP_REPEAT, number=LOOP_NUMBER))
        print(f"  {label:<25}{best / LOOP_NUMBER * 1e9:>5.2f}")


if __name__ == "__main__":
    main()
