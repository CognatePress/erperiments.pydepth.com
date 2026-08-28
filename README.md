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
python3 gil/scaling.py
python3 gil/switchinterval.py
python3 asynccost/calls.py
python3 typehints/runtime.py
```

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
| `objshape/` | The Shape of a Python Object |
| `importtime/` | What `import` Actually Does |
| `gil/` | The GIL Is Not a Lock on Your CPU |
| `asynccost/` | The Real Cost of an `async` Call |
| `djangoreq/` | Where Your Django Request Time Actually Goes |
| `typehints/` | Type Hints at Run Time |

## House rules

- A harness prints its interpreter version and platform in its first line of
  output. An entry that quotes a number quotes that line with it.
- Timings are the best or the median of a repeat loop, never a single run, and
  the script says which.
- If a result cannot be reproduced from a file in here, it does not get
  published. Terminal output in an entry is pasted, never retyped.
