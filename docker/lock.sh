#!/bin/bash
# Regenerates docker/requirements.txt (every version pinned, with hashes) from
# docker/requirements.in, inside the same base image the Dockerfile uses.
# Run it only when requirements.in changes; the lock is versioned.
#
#   docker/lock.sh            (from the root of this repository)
set -euo pipefail

cd "$(dirname "$0")"
BASE=$(sed -n 's/^ARG BASE_IMAGE=//p' Dockerfile)

docker run --rm -v "$PWD:/lock" -w /lock "$BASE" bash -c '
  set -e
  apt-get update -qq && apt-get install -y -qq --no-install-recommends libhdf5-dev pkg-config gfortran libopenblas-dev liblapack-dev >/dev/null
  pip install -q --root-user-action=ignore "pip-tools==7.7.0"
  pip-compile -q --generate-hashes --allow-unsafe --strip-extras \
    --output-file requirements.txt requirements.in
'
echo "docker/requirements.txt regenerated"
