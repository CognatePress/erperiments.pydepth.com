#!/usr/bin/env bash
# Build the sandbox images. This is the only step that needs the network
# (base image pull, pip, the CPython source tarball); running never does.
# Writes the resulting image IDs to image-ids.txt next to this script, so the
# output pasted into an entry can be traced to the image that produced it.
#
# usage: experiments/sandbox/build.sh
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

if [ -n "${DOCKER:-}" ]; then
  docker_bin="$DOCKER"
elif command -v docker >/dev/null 2>&1; then
  docker_bin="docker"
else
  docker_bin="/usr/local/bin/docker"
fi

"$docker_bin" build --target default -t pydepth-sandbox:default "$here"
"$docker_bin" build --target ft -t pydepth-sandbox:ft "$here"

{
  echo "# Written by build.sh. Image IDs of the sandbox images last built."
  echo "default $("$docker_bin" image inspect --format '{{.Id}}' pydepth-sandbox:default)"
  echo "ft $("$docker_bin" image inspect --format '{{.Id}}' pydepth-sandbox:ft)"
} > "$here/image-ids.txt"
cat "$here/image-ids.txt"
