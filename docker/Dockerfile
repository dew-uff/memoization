# The image that runs every experiment of the evaluation, with and without the
# caching mechanism: one Python (3.13.18) for the nine experiments.
#
# Build from the root of this repository (the context must hold experiments/):
#   docker build -f docker/Dockerfile -t memoization-experiments:py3.13 .
#
# Every Python package is pinned in docker/requirements.txt, with its hash
# (regenerate it with docker/lock.sh); the base image is pinned by digest.
# Python 3.13 is the newest that runs the nine experiments unchanged: see
# docker/requirements.in.

ARG BASE_IMAGE=python:3.13.18-bookworm@sha256:24350ce1cdf71fde4eb3d42047cb2e822b461d9ec32308138e0fec7d450c4135
FROM ${BASE_IMAGE}

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore

# Compilers and libraries for the packages built from source on Python 3.13
# (SciPy 1.13, lenstronomy), and OpenCL for PyRQA (exp8).
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gfortran \
        pkg-config \
        libopenblas-dev \
        liblapack-dev \
        libhdf5-dev \
        ocl-icd-opencl-dev \
        ocl-icd-libopencl1 \
        pocl-opencl-icd \
        clinfo \
    && rm -rf /var/lib/apt/lists/*

COPY docker/requirements.txt docker/requirements-nodeps.txt /tmp/deps/
RUN pip install --require-hashes -r /tmp/deps/requirements.txt \
    && pip install --no-deps --require-hashes -r /tmp/deps/requirements-nodeps.txt

# The memoization tool, without its dependencies: requirements.txt holds them.
# docker/dist/ holds a wheel built locally, only while a release candidate is
# validated (the [t] lets the build go on when the folder does not exist).
COPY docker/requirements-speedupy.txt docker/dis[t] /tmp/speedupy/
RUN pip install --no-deps --require-hashes -r /tmp/speedupy/requirements-speedupy.txt \
    && rm -rf /tmp/speedupy

# The two packages the experiments ship with their sources, installed as they
# are, without their own pins (see docker/requirements.in, exp7 and exp8).
COPY experiments/07_squirrel /tmp/pkgs/squirrel
COPY experiments/08_detecting_paleoclimate_transitions/pyleoclim_util /tmp/pkgs/pyleoclim_util
RUN pip install --no-deps /tmp/pkgs/squirrel /tmp/pkgs/pyleoclim_util \
    && rm -rf /tmp/pkgs

# What the image holds, for the record of each run. pip check must report only
# pyleoclim's pins of LiPD, pandas and seaborn, left unmet on purpose: anything
# else, the memoization tool's requirements first, stops the build.
RUN python -V && pip freeze > /opt/pip-freeze.txt \
    && (pip check || true) | grep -v '^pyleoclim ' | tee /tmp/pip-check.txt \
    && ! grep -q . /tmp/pip-check.txt \
    && rm -rf /tmp/deps /tmp/pip-check.txt

WORKDIR /app
CMD ["bash"]
