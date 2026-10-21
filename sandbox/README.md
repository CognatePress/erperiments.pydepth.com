# sandbox

Reproductions under `experiments/repro/` run only here, never on the host (ADR-021).

**Build** (once, needs the network): `experiments/sandbox/build.sh`. It builds `pydepth-sandbox:default` (CPython 3.15.0, GIL enabled, plus the pinned Django, SQLAlchemy and FastAPI) and `pydepth-sandbox:ft` (CPython 3.15.0 built from the source tarball with `--disable-gil`, stdlib only), then writes both image IDs to `image-ids.txt`. Packages install with `--require-hashes` from `requirements.txt`; the base image is pinned by digest. Docker is expected at `docker` on `PATH` or `/usr/local/bin/docker`; override with `DOCKER=`.

**Run:** `experiments/sandbox/run.sh [--ft] repro/<subject>/<name>.py`. A relative path is tried against the current directory first, then against `experiments/`. The container has no network, a read-only root, `experiments/repro/` mounted read-only and nothing else from the host, user 65534, 1 CPU, 512 MB, a writable `/tmp` only, and a wall-clock limit of `SANDBOX_TIMEOUT` seconds (a whole number of 1 or more, default 60; 0 is rejected with exit 2 because GNU `timeout` reads it as "no limit"; exit 137 on expiry).

**Output:** `run.sh` adds nothing to stdout, so the output an entry pastes is exactly what `python3 script.py` prints (the one exception is a NUL byte in the first line, which is dropped; such a line is not a banner and ends in exit 3). The first line must be the ADR-013 banner, `CPython <version> (GIL enabled|disabled), <system> <machine>`; if it is not, `run.sh` says so on stderr and exits 3. Scripts get the banner from `repro/_smoke/_banner.py` (a scratch repro that is pasted into an entry carries the same lines inline). Framework repros print the package versions right after the banner. A script whose output differs between two consecutive runs is not publishable.

`repro/_smoke/` holds the checks for the sandbox itself.

## Archive harnesses

`experiments/sandbox/run.sh [--ft] --archive <harness path>` runs one harness from the archive (ADR-013) with the same isolation flags. The path is a `.py` file in a subdirectory of `experiments/` other than `repro/` and `sandbox/` (or any hidden directory such as `.git`); anything else exits 2. It is resolved like a repro path: the current directory first, then `experiments/`. Only that harness's own directory is mounted, read-only, at `/harness`, so `importtime/phases.py` sees `importtime/` and nothing else. `repro/` is not mounted in this mode, and the `repro/` mode is unchanged.

The first line must be the ADR-013 banner of the archive, `python <version> on <platform>`, optionally followed by a parenthesised build label and then by a comma tail (`gil/scaling.py` prints `python 3.15.0 on linux, 1 cores, GIL enabled`); otherwise exit 3, as for repros. `djangoreq/requesttime.py` prints `python <version>, django ...` with no platform, so it is not an ADR-013 banner and exits 3 in archive mode. Two files are exempt, because ADR-023 records that they print no banner: `evalloop/across.py` and `evalloop/encoding.py`. `run.sh` skips the banner check for exactly those two paths and passes their output through; the list is closed. The harness gets no arguments, so the interpreter it measures is the container's own (`python3`); a harness that takes extra interpreters runs against that one alone. A harness that spawns child interpreters, or that is timed over many repeats, may need `SANDBOX_TIMEOUT` raised above 60.

Archive output is a check on the container, not a replacement for the machine named in a published entry: timings, throughput and allocator figures from here are those of a 1-CPU, 512 MB Linux container, and only the shape (ordering, which side is larger, order of magnitude) is comparable.

## Bytecode

The images do not set `PYTHONDONTWRITEBYTECODE`, and the stdlib (both targets) and the installed packages (`default`) are precompiled with `compileall` at build time. The root stays read-only at run time, so nothing is written, but an import finds a `.pyc` and unmarshals it instead of compiling the source. Without that, an import-time harness would attribute compile time to the "unmarshal" stage. A harness's own file lives on the read-only `/harness` or `/repro` mount and is compiled from source each run, as it was before.
