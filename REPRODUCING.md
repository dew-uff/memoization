# Reproducing the evaluation with the memoization tool 2.0

This document describes how to reproduce the experimental evaluation of the
caching mechanism with release **2.0.0rc3** of the memoization tool
([dew-uff/speedupy](https://github.com/dew-uff/speedupy), tag `2.0.0rc3`). Every
experiment runs in one Docker image, with every dependency pinned, from a
pristine copy of its folder: the sources of the experiments are never changed.

| Path | Content |
| :--- | :--- |
| `docker/Dockerfile` | The image of the nine experiments: Python 3.13.18, pinned by digest |
| `docker/requirements.in` | The top-level dependencies, commented experiment by experiment |
| `docker/requirements.txt` | The lock: every package with its version and hash (generated) |
| `docker/requirements-nodeps.txt` | `ammonyte`, installed without its dependencies (see below) |
| `docker/requirements-speedupy.txt` | The memoization tool: the wheel of the release, with its hash |
| `docker/lock.sh` | Regenerates the lock inside the base image |
| `docker/Dockerfile.dockerignore` | The build context: only what the image copies |
| `harness/experiments.py` | The nine experiments, their scripts and their five inputs each (those of `run.sh`) |
| `harness/configs.py` | The configurations of each phase, and the servers they need |
| `harness/servers.py` | The database servers, in containers pinned by digest |
| `harness/common.py` | What validation and timing share: pristine copies, containers, environment |
| `harness/validate.py` | Checks that every experiment runs and memoizes correctly; records the reference outputs |
| `harness/run.py` | The timing runs of one phase |
| `harness/report.py` | The processed results of a phase, as far as it has run |
| `harness/notify.py` | E-mails the report after each repetition and at a failure (address in the git-ignored `harness/notify.local`) |
| `validation/<UTC time>/` | The records of each validation: logs, `summary.md`, `summary.json`, `pip-freeze.txt` |
| `results/` | The timing records: `runs/`, `phases/`, `expected/` (reference outputs), `reports/` |

## Requirements

- Linux on x86_64 (the image installs the Linux x86_64 wheel of the tool, which
  holds its native hash libraries). The evaluation ran on an Intel Core
  i7-8700K (6 cores, 12 threads), 32 GB of RAM, a Samsung 970 EVO Plus NVMe SSD,
  Ubuntu 26.04, kernel 7.0.
- Docker, with BuildKit (the default since Docker 23). The evaluation ran with
  Docker 29.1.3, rootless; a rootful Docker works the same.
- Python 3.10 or later on the host, standard library only, to run the harness.
- Git: the harness copies each experiment from the commit checked out
  (`git archive HEAD`).
- About 5 GB of disk for the image and 10 minutes to build it (SciPy 1.13.1 and
  lenstronomy compile from source), plus about 3 GB for the server images.
- The ports of Redis (6379), MongoDB (27017), MySQL (3306) and Memcached (11211)
  free: the harness starts its own servers there. **The tool's setup erases the
  data of the server it prepares**, so never run the harness where a server of
  your own listens on those ports.
- The working copies of the runs go to `work/`, inside this repository: on the
  same disk as the Docker volumes of the servers, never in a tmpfs `/tmp`, so
  that every storage writes to the same SSD.

## Step 1: build the image

From the root of this repository:

```bash
docker build -f docker/Dockerfile -t memoization-experiments:py3.13 .
```

The build fails if any package does not match the hash of the lock, and if
`pip check` reports any unmet requirement other than those of pyleoclim, left
unmet on purpose (see "Why the environment is as it is").

## Step 2: validate the experiments

Before the timing runs of a phase, its configurations are checked on the five
inputs of every experiment:

```bash
python3 harness/validate.py memarch --input all --jobs 4
python3 harness/validate.py storage --mem-arch <phase 1 choice> --input all --jobs 4
python3 harness/validate.py retrieval --mem-arch <choice> --storage <phase 2 choice> --input all --jobs 4
python3 harness/validate.py            # only the reference configuration, lightest input
```

For each experiment and input, in one container per step, from pristine copies:

1. **no-cache:** the setup, then the script with `--exec-mode no-cache`. Its
   output, without the elapsed times, is the reference: it is written to
   `results/expected/<experiment>/in<N>.txt`, and every timing run is compared
   against it;
2. for each configuration with the cache, in a copy of its own: the setup
   (`speedupy-setup -s <storage>`), then **cold** (empty cache, RQ1) and
   **re-exec** (same input, cache populated, RQ2), both with `--profile`.

A configuration passes when every command exits 0, cold and re-exec print the
reference (only the elapsed times the scripts print are masked), and the
memoization is consistent: re-exec hits the cache in every call it makes that
is not too fast to memoize, and cold left cache entries exactly when it cached
calls. The checks time nothing: their containers are not pinned and `--jobs`
runs several at once. The exit status is 0 when every check passes;
`validation/<UTC time>/summary.md` is the report.

Expected result: every check passes. Six experiments memoize (exp1, exp2,
exp6 to exp9) and re-execute much faster; in exp3, exp4 and exp5 every call is
too fast to memoize under `-mt 0.01`, so they cache nothing, as the article
describes.

## Step 3: the timing runs

The evaluation compares the approaches of one component at a time, in three
phases, each run with the approach the earlier phases chose:

```bash
python3 harness/run.py memarch                                        # phase 1
python3 harness/run.py storage --mem-arch <phase 1 choice>            # phase 2
python3 harness/run.py retrieval --mem-arch <choice> --storage <phase 2 choice>   # phase 3
```

| Phase | Configurations (all with MuseAir and `-mt 0.01`) |
| :--- | :--- |
| 1. memory architecture | no-cache; `0-dict` (no data structure), `2-dict-fast`, `memcached-wb`; file storage, lazy-sequential |
| 2. storage | file, SQLite, Redis, MongoDB with GridFS, MySQL; the phase 1 choice, lazy-sequential |
| 3. retrieval strategy | lazy-, function- and eager-sequential; the choices of phases 1 and 2 |

A configuration runs once: the one a phase chose is the one the next phase
reuses, and no-cache runs in phase 1 only (a record that exists is never run
again, so the same command also resumes an interrupted phase). The memory
architectures are one per family: no data structure, one dictionary approach
(`2-dict-fast`, the most promising of the first run) and one Memcached approach
(write-back, which persists at the end of the execution as `2-dict-fast` does).
Every storage of the first run stays. The retrieval strategies run sequentially
only: loading the cache in a thread showed no gain in the first run.

**The choice between phases** is the authors', written before the runs: first
the statistically significant differences (Wilcoxon signed-rank with Holm's
correction, after Friedman), then the effect size (rank-biserial), then the
average rank, then the descriptive statistics; RQ3 decides, and RQ1 and RQ2
break ties.

**Units.** For each experiment, from a pristine copy each:

- RQ1/RQ2, one unit per input: the setup, the cold start and the re-execution of
  that input (no-cache: one run of it);
- RQ3, one unit per order of the five inputs: the setup, then the five inputs in
  that order, the cache kept between them. The orders are those of the first
  run of the evaluation: ascending computing effort, descending, and the random
  orders [2,3,5,4,1], [1,4,3,2,5] and [2,5,4,1,3] (inputs numbered 1 to 5).

**Protocol.**

- Ten repetitions. In each, for each experiment, the configurations run in an
  order rotated by one at every repetition, so that no configuration always
  runs first or last.
- A rest of 600 s before each repetition, for the disk to settle.
- Each run in a container of its own, pinned with `taskset` to CPU 5 (core 5,
  whose sibling CPU 11 gets nothing of the harness); the harness runs on CPU 4
  and the servers on CPU 3. Rootless Docker has no cpuset controller, hence
  `taskset` inside the container.
- `PYTHONHASHSEED=0` and one thread for the numerical libraries
  (`OMP_NUM_THREADS=1` and the like). No seed is injected into the scripts'
  own random numbers.
- The time of a run is the one the script prints (`--measure-time`,
  `TOTAL EXECUTION TIME`): it includes loading and saving the cache, not the
  start of the interpreter. The wall time of the container is recorded too.
- Every run is compared with the reference output of no-cache; a run that
  fails or prints something else stops the phase.
- Interference is sampled every second: other users' processes (kernel
  threads left out), the work of others on the run CPU (its busy time minus the
  CPU time of the run), the run CPU's frequency and thermal throttling. A unit
  past the thresholds of `run.py` (`DISTURBED`) runs again, up to twice; every
  attempt is kept, and a unit still disturbed is kept and flagged.
- After each repetition, and at a failure, `harness/notify.py` e-mails the
  report of `harness/report.py` to the address in `harness/notify.local`.

**Results.** `results/runs/<configuration>/<experiment>/<unit>/repNN.json`, one
per unit and repetition, with each run's printed time, wall time, CPU time,
exit status, cache size, comparison with the reference and interference;
`results/phases/` records each phase's choices, image, servers, machine and
pip freeze. The analysis takes, for each input, the median of the ten
repetitions; the time of an RQ3 order is the sum of the medians of its inputs.

```bash
python3 harness/report.py memarch      # the processed results so far
```

## Why the environment is as it is

**Python 3.13.** It is the newest Python that runs the nine experiments without
changing their code. exp3 (sphere potentials) imports
`scipy.integrate.cumtrapz`, removed in SciPy 1.14, and exp6 (eq solver) assigns a
one-element array to an array element, an error from NumPy 2.4. The image pins
NumPy 2.2.6 and SciPy 1.13.1, which have no wheels for Python 3.14 or later.

**The memoization tool 2.0.0rc3.** It declares numpy as a range and scipy as an
optional extra (tool issue #186), so it installs next to the versions the
experiments need, and it identifies classes in its cache keys (tool issue
#185), which the MDAnalysis experiment (exp9) needs. It is installed with
`--no-deps`, after the lock, which holds its requirements: `xxhash==4.1.0`,
`cloudpickle==3.1.3` and the drivers of its extra `all`; `pip check` verifies
them. Before the release, the same commit was validated with a wheel built by
the tool's own `.github/scripts/build-wheels.py`.

**exp3 compiles its Cython extension at setup.** The repository holds
`dnacc/generic.pyx` and binaries for older Pythons only; the harness runs
`cython generic.pyx && python setup.py build_ext --inplace` in `dnacc/`, as the
experiment's README says, before the tool's setup.

**exp7 generates its data cube at setup** (`python simulate_mock_datacube.py`),
as the first run of the evaluation did.

**exp8 (pyleoclim, ammonyte, LiPD).** pyleoclim is installed from the copy the
experiment ships (`pyleoclim_util/`) without its dependencies: its `setup.py`
pins pandas 2.1.4, seaborn 0.12.2 and LiPD 0.2.8.8, which do not install on
Python 3.13; the image has the versions the lock resolves, and `pip check`
reports these three pins, the only unmet requirements allowed. `ammonyte`
requires `pyleoclim>=0.7.0`, which would install another pyleoclim from PyPI
over the experiment's own copy, so it is installed without its dependencies
too; its other requirement, PyRQA, is in the lock. LiPD imports the module
`cgi`, removed from Python 3.13: `legacy-cgi` provides it.

**exp7 (squirrel)** is installed from the copy the experiment ships, without its
dependencies, which are in the lock (`lenstronomy==1.13.5`, as in the first run
of the evaluation).

**Pristine copies.** The experiments write into their own folders (images, data
cubes, cache), so each run starts from `git archive HEAD` of its folder, never
from the working tree.

## Regenerating the lock

Only when `docker/requirements.in` changes:

```bash
docker/lock.sh
```

It runs `pip-compile --generate-hashes` inside the base image of the
Dockerfile, so the lock is resolved for Python 3.13.18 on Linux x86_64. Review
the diff of `docker/requirements.txt` before committing it.

## Updating the memoization tool

`docker/requirements-speedupy.txt` names the wheel and its sha256. For a new
release, take the Linux x86_64 wheel from TestPyPI (or PyPI, from 2.0.0 on):

```bash
curl -s https://test.pypi.org/pypi/speedupy/<version>/json | python3 -c "import json,sys; [print(u['url'], u['digests']['sha256']) for u in json.load(sys.stdin)['urls'] if 'manylinux_2_28_x86_64' in u['filename']]"
```

If the release changes the tool's own requirements, update their pins in
`docker/requirements.in` and regenerate the lock. Then rebuild the image and run
the validation again.

To validate a commit before it is released, build its wheels with the tool's
script (`uv run --no-project python .github/scripts/build-wheels.py <dir>` in a
checkout of the tool), copy the Linux x86_64 one into `docker/dist/` (ignored by
git), and point `requirements-speedupy.txt` at
`/tmp/speedupy/<wheel file> --hash=sha256:<its sha256>`.
