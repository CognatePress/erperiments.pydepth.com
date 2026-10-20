# sandbox

Reproductions under `experiments/repro/` run only here, never on the host (ADR-021).

**Build** (once, needs the network): `experiments/sandbox/build.sh`. It builds `pydepth-sandbox:default` (CPython 3.15.0, GIL enabled, plus the pinned Django, SQLAlchemy and FastAPI) and `pydepth-sandbox:ft` (CPython 3.15.0 built from the source tarball with `--disable-gil`, stdlib only), then writes both image IDs to `image-ids.txt`. Packages install with `--require-hashes` from `requirements.txt`; the base image is pinned by digest. Docker is expected at `docker` on `PATH` or `/usr/local/bin/docker`; override with `DOCKER=`.

**Run:** `experiments/sandbox/run.sh [--ft] repro/<subject>/<name>.py`. A relative path is tried against the current directory first, then against `experiments/`. The container has no network, a read-only root, `experiments/repro/` mounted read-only and nothing else from the host, user 65534, 1 CPU, 512 MB, a writable `/tmp` only, and a wall-clock limit of `SANDBOX_TIMEOUT` seconds (a whole number of 1 or more, default 60; 0 is rejected with exit 2 because GNU `timeout` reads it as "no limit"; exit 137 on expiry).

**Output:** `run.sh` adds nothing to stdout, so the output an entry pastes is exactly what `python3 script.py` prints (the one exception is a NUL byte in the first line, which is dropped; such a line is not a banner and ends in exit 3). The first line must be the ADR-013 banner, `CPython <version> (GIL enabled|disabled), <system> <machine>`; if it is not, `run.sh` says so on stderr and exits 3. Scripts get the banner from `repro/_smoke/_banner.py` (a scratch repro that is pasted into an entry carries the same lines inline). Framework repros print the package versions right after the banner. A script whose output differs between two consecutive runs is not publishable.

`repro/_smoke/` holds the checks for the sandbox itself.
