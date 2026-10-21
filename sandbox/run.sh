#!/usr/bin/env bash
# Run one script inside the sandbox container (ADR-021, ADR-023).
#
# usage: experiments/sandbox/run.sh [--ft] <repro path>
#        experiments/sandbox/run.sh [--ft] --archive <harness path>
#
# Reproduction mode (default). <repro path> is a .py file under
# experiments/repro/. A relative path is tried against the current directory
# first, then against the experiments repository root, so both
# `repro/_smoke/banner.py` (the sources[].harness form, from anywhere) and
# `banner.py` (from inside repro/_smoke/) work. Only experiments/repro/ is
# mounted into the container, at /repro. The first line of output must be the
# ADR-021 banner.
#
# Archive mode (--archive). <harness path> is a .py file in a subdirectory of
# experiments/ other than repro/ and sandbox/ (and not under a hidden directory
# at any depth), resolved the same way. Only that harness's own directory is
# mounted, read-only, at /harness; the isolation flags are the same. The first
# line of output must be the ADR-013 banner, `python <version> on <platform>`,
# optionally followed by a parenthesised build label and then by a comma tail
# (`, 1 cores, GIL enabled`). Exactly two files are exempt from that check,
# because ADR-023 records that they print no banner: evalloop/across.py and
# evalloop/encoding.py. The list is closed; any other file without a banner
# exits 3.
#
# Nothing is executed on the host: the host side of this script only validates
# the path, starts the container and checks the first line of its output.
#
# Environment:
#   SANDBOX_TIMEOUT  wall-clock limit, whole seconds >= 1 (default 60); on expiry the
#                    script is killed and run.sh exits 137.
#   DOCKER           docker binary (default: docker on PATH, else
#                    /usr/local/bin/docker).
#
# Exit status: the script's own (137 on timeout); 2 for a usage or path error;
# 3 when the script exited 0 but its first line of output is not the banner
# the mode requires. run.sh never adds a line to stdout; the banner problem is
# reported on stderr.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
root="$(cd "$here/.." && pwd -P)"
repro_dir="$root/repro"

usage() {
  echo "usage: $0 [--ft] [--archive] <path, e.g. repro/_smoke/banner.py or --archive importtime/phases.py>" >&2
  exit 2
}

image="pydepth-sandbox:default"
archive=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --ft) image="pydepth-sandbox:ft"; shift ;;
    --archive) archive=1; shift ;;
    *) break ;;
  esac
done
[ "$#" -eq 1 ] || usage
arg="$1"

limit="${SANDBOX_TIMEOUT:-60}"
case "$limit" in
  '' | *[!0-9]* | 0 | 0[0-9]*)
    # GNU timeout treats 0 as "no limit", so 0 must never reach it.
    echo "run.sh: SANDBOX_TIMEOUT must be a whole number of seconds, 1 or more" >&2
    exit 2
    ;;
esac

case "$arg" in
  /*) candidate="$arg" ;;
  *)
    if [ -f "$PWD/$arg" ]; then
      candidate="$PWD/$arg"
    else
      candidate="$root/$arg"
    fi
    ;;
esac

if [ ! -f "$candidate" ]; then
  echo "run.sh: no such file: $arg" >&2
  exit 2
fi
resolved_dir="$(cd "$(dirname "$candidate")" && pwd -P)"
resolved="$resolved_dir/$(basename "$candidate")"

if [ "$archive" = 0 ]; then
  case "$resolved" in
    "$repro_dir"/*.py) ;;
    *)
      echo "run.sh: $arg is not a .py file under experiments/repro/" >&2
      exit 2
      ;;
  esac
  mount_src="$repro_dir"
  mount_dst="/repro"
  inner="/repro/${resolved#"$repro_dir"/}"
  check_banner=1
  # ADR-013 banner, as ADR-021 narrows it:
  # <impl> <version> (GIL enabled|disabled), <system> <machine>
  banner_re='^CPython [0-9][^ ]* \(GIL (enabled|disabled)\), [A-Za-z0-9_.-]+ [A-Za-z0-9_.-]+$'
  banner_hint='CPython <version> (GIL enabled|disabled), <system> <machine>'
else
  rel="${resolved#"$root"/}"
  case "$resolved" in
    "$root"/repro/* | "$root"/sandbox/* | "$root"/.*/* | "$root"/*/.*/*)
      echo "run.sh: $arg is under repro/, sandbox/ or a hidden directory; archive mode runs harnesses only" >&2
      exit 2
      ;;
    "$root"/*/*.py) ;;
    *)
      echo "run.sh: $arg is not a .py file in a subdirectory of experiments/" >&2
      exit 2
      ;;
  esac
  mount_src="$resolved_dir"
  mount_dst="/harness"
  inner="/harness/$(basename "$resolved")"
  check_banner=1
  # ADR-023: these two print no banner; the list is closed.
  case "$rel" in
    evalloop/across.py | evalloop/encoding.py) check_banner=0 ;;
  esac
  # ADR-013: python <version> on <platform>, an optional "(<build>)" and a ", <tail>" after.
  banner_re='^python [0-9]+\.[0-9]+[^ ]*( free-threading build)?( \([^)]*\))? on [A-Za-z0-9_.-]+( \([^)]*\))?(, [^ ].*)?$'
  banner_hint='python <version> on <platform>'
fi

if [ -n "${DOCKER:-}" ]; then
  docker_bin="$DOCKER"
elif command -v docker >/dev/null 2>&1; then
  docker_bin="docker"
else
  docker_bin="/usr/local/bin/docker"
fi

if ! "$docker_bin" image inspect "$image" >/dev/null 2>&1; then
  echo "run.sh: image $image not found; run experiments/sandbox/build.sh first" >&2
  exit 2
fi

# Pass stdout through while remembering whether its first line is a banner.
# Everything after the first line is copied verbatim by cat; the first line goes
# through `read -r`, so a missing final newline stays missing but a NUL byte in
# that line would be dropped. A line with a NUL cannot be a banner, so it ends in
# the exit 3 failure anyway; a real banner never contains one.
# With check_banner=0 (the two ADR-023 files) the line is passed through and
# not checked.
pass_through() {
  local first="" has_newline=1
  IFS= read -r first || has_newline=0
  if [ "$has_newline" = 0 ] && [ -z "$first" ]; then
    [ "$check_banner" = 0 ] && return 0
    return 3
  fi
  if [ "$has_newline" = 1 ]; then
    printf '%s\n' "$first"
  else
    printf '%s' "$first"
  fi
  cat
  [ "$check_banner" = 0 ] && return 0
  [[ $first =~ $banner_re ]] || return 3
}

# --init: the script is not PID 1, so signals and zombies are handled.
# timeout runs inside the container, so a killed docker CLI cannot leave a
# runaway script behind past the limit.
set +e
"$docker_bin" run --rm --init \
  --network=none \
  --read-only \
  --tmpfs /tmp \
  --user 65534:65534 \
  --cpus 1 \
  --memory 512m \
  --memory-swap 512m \
  --pids-limit 256 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,source=$mount_src,target=$mount_dst,readonly" \
  --entrypoint timeout \
  "$image" -s KILL "$limit" python3 "$inner" | pass_through
statuses=("${PIPESTATUS[@]}")
set -e

run_rc="${statuses[0]}"
banner_rc="${statuses[1]}"

if [ "$banner_rc" -ne 0 ]; then
  echo "run.sh: the first line of output is not an ADR-013 banner (expected: $banner_hint)" >&2
  if [ "$run_rc" -eq 0 ]; then
    exit 3
  fi
fi
exit "$run_rc"
