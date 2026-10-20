# experiments

Every number published on pydepth.com comes from a script in this directory, run
on the machine and interpreter named beside it in the entry. Nothing here is
library code; each file is a harness that prints a table and exits.

The environment for the current launch set:

```
python 3.13.2 (CPython, GIL enabled), macOS on Apple silicon, 12 cores
django 5.1.15, sqlite3 in memory
```

## Running

The stdlib harnesses need nothing but a 3.13 interpreter:

```bash
python3 objshape/sizes.py
python3 objshape/access.py
python3 importtime/cost.py
python3 importtime/phases.py
python3 importtime/attribution.py
python3 objshape/containers.py
python3 objshape/deepsize.py
python3 evalloop/specialise.py
python3 evalloop/encoding.py
python3 gil/scaling.py
python3 gil/switchinterval.py
python3 asynccost/calls.py
python3 typehints/runtime.py
```

Some harnesses compare interpreters and take their paths as arguments.
`containers.py` and `encoding.py` measure the interpreter running them first
and then each path given; `across.py` measures only the paths given (itself,
when there are none); `lazy.py` takes one path and measures that:

```bash
python3 evalloop/across.py /path/to/python3.14 /path/to/python3.15
python3 objshape/containers.py /path/to/python3.14
python3 evalloop/encoding.py /path/to/python3.15
python3 importtime/lazy.py /path/to/python3.15   # `lazy import` needs 3.15
```

`encoding.py` skips its
Latin-1 rows, and says so, on a machine without an `en_US.ISO8859-1` locale.
`CONTAINERS_CLIFF_INSTANCES` lowers the instance count of the field-count table
in `containers.py` (default 200,000) for runs under a memory cap.

The Django harness needs its own environment:

```bash
python3 -m venv .venv
.venv/bin/pip install "django==5.1.*"
.venv/bin/python djangoreq/requesttime.py
```

`uv` works too, if you have it: `uv run --extra django python djangoreq/requesttime.py`.

## What belongs to what

| Directory | Entry |
|---|---|
| `objshape/` | The Shape of a Python Object; The Cost of a Field; What `getsizeof` Does Not Count |
| `evalloop/` | Slots Did Not Get Slower; UTF-8 by Default Fixes a Silent Bug |
| `importtime/` | What `import` Actually Does; Import Time Is Not Import Cost; What `lazy import` Defers |
| `gil/` | The GIL Is Not a Lock on Your CPU |
| `asynccost/` | The Real Cost of an `async` Call |
| `djangoreq/` | Where Your Django Request Time Actually Goes |
| `typehints/` | Type Hints at Run Time |

## House rules

- A harness prints its interpreter version and platform in its first line of
  output. An entry that quotes a number quotes that line with it. The two
  harnesses that run several interpreters side by side, `evalloop/across.py`
  and `evalloop/encoding.py`, print no banner (ADR-023): every row of their
  tables carries its own interpreter version.
- Timings are the best or the median of a repeat loop, never a single run, and
  the script says which.
- If a result cannot be reproduced from a file in here, it does not get
  published. Terminal output in an entry is pasted, never retyped.
