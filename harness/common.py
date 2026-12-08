"""What the validation and the timing runs share: the pristine copies, the
containers the scripts run in, their environment, and the reading of outputs."""

import re
import shlex
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
IMAGE = "memoization-experiments:py3.13"

# The CPUs of the i7-8700K of the evaluation (core N holds CPUs N and N+6):
# the runs on CPU 5, whose sibling 11 gets nothing of ours, the harness on CPU
# 4 and the database servers on CPU 3. Rootless Docker has no cpuset
# controller, so each run pins itself with taskset inside its container.
RUN_CPU = 5
HARNESS_CPU = 4
SERVER_CPU = 3

# The environment of every run: the hash seed fixed (the order of sets of
# strings), and one thread for the numerical libraries, since each run gets one
# CPU. The scripts' own random numbers are left as they are: no seed is injected.
ENV = {
    "PYTHONHASHSEED": "0",
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1",
    "NUMEXPR_NUM_THREADS": "1",
    "VECLIB_MAXIMUM_THREADS": "1",
    "BLIS_NUM_THREADS": "1",
    "NUMBA_NUM_THREADS": "1",
    "POCL_MAX_PTHREAD_COUNT": "1",
    "MPLBACKEND": "Agg",
}

REPORTED = re.compile(r"^TOTAL EXECUTION TIME: ([0-9.e+-]+)\s*$", re.M)
TIME_LINE = re.compile(r"^-?\d+(\.\d+)?(e-?\d+)?$")
PROFILER = re.compile(r"-+ Profiler -+\n.*?\n-{20,}\n", re.S)
COUNTERS = {
    "calls": r"Number of calls to @deterministic: (\d+)",
    "hits": r"Number of cache hits: (\d+)",
    "too_fast": r"Number of function calls too fast to memoize: (\d+)",
}


def pristine_copy(exp, dest):
    """The experiment's folder as committed (HEAD), extracted into dest."""
    archive = subprocess.run(
        ["git", "-C", str(REPO), "archive", "--format=tar", "HEAD", f"experiments/{exp.folder}"],
        check=True, capture_output=True,
    ).stdout  # fmt: skip
    prefix = f"experiments/{exp.folder}/"
    with tempfile.TemporaryFile() as f:
        f.write(archive)
        f.seek(0)
        with tarfile.open(fileobj=f) as tar:
            members = []
            for m in tar.getmembers():
                if m.name.startswith(prefix):
                    m.name = m.name[len(prefix):]
                    members.append(m)
            tar.extractall(dest, members=members, filter="data")


def setup_command(exp, storage):
    """The experiment's own preparation, then the tool's setup."""
    steps = [f"({c})" for c in exp.prepare] + [f"speedupy-setup -s {storage} {shlex.quote(exp.script)}"]
    return " && ".join(steps)


def script_command(exp, input_index, options, extra=()):
    """The run of one input: no-cache when options is None."""
    args = shlex.join(exp.inputs[input_index])
    mode = ["--exec-mode", "no-cache"] if options is None else [*options, "--exec-mode", "manual"]
    return f"python {shlex.quote(exp.script)} {args} {shlex.join(mode + ['--measure-time', *extra])}"


TIMES = re.compile(r"^(\d+)m([0-9.]+)s (\d+)m([0-9.]+)s$")


def docker_run(copy, workdir, command, pin=True, image=IMAGE):
    """One command in a fresh container: (exit status, stdout, stderr, wall s, cpu s).

    The wall time includes the start of the container; the time the evaluation
    reports is the one the script prints (TOTAL EXECUTION TIME). cpu is the
    user + system CPU time of the command's processes (the shell's `times`),
    which the harness subtracts from the run CPU's busy time to find the work
    of others on that CPU."""
    inner = f"{command}; __status=$?; times >&2; exit $__status"
    if pin:
        inner = f"exec taskset -c {RUN_CPU} bash -c {shlex.quote(inner)}"
    env = [x for k, v in ENV.items() for x in ("-e", f"{k}={v}")]
    started = time.monotonic()
    proc = subprocess.run(
        ["docker", "run", "--rm", "--network", "host", *env,
         "-v", f"{copy}:/app", "-w", f"/app/{workdir}".rstrip("/"),
         image, "bash", "-c", inner],
        capture_output=True, text=True,
    )  # fmt: skip
    wall = time.monotonic() - started
    stderr, cpu = proc.stderr, None
    lines = stderr.rstrip("\n").split("\n")
    m = TIMES.match(lines[-1]) if lines else None
    if m and len(lines) >= 2 and TIMES.match(lines[-2]):
        cpu = 60 * int(m.group(1)) + float(m.group(2)) + 60 * int(m.group(3)) + float(m.group(4))
        stderr = "\n".join(lines[:-2]) + ("\n" if len(lines) > 2 else "")
    return proc.returncode, proc.stdout, stderr, wall, cpu


def reported(stdout):
    """The time the script printed (--measure-time), or None."""
    found = REPORTED.findall(stdout)
    return float(found[-1]) if found else None


def masked(stdout):
    """stdout without the Profiler block and the elapsed times."""
    keep = []
    for line in PROFILER.sub("", stdout).splitlines():
        s = line.strip()
        if s.startswith("TOTAL EXECUTION TIME:") or TIME_LINE.match(s):
            continue
        if re.match(r"^Elapsed time .* seconds$", s):
            continue
        keep.append(line.rstrip())
    return keep


def counters(stdout):
    out = {}
    for name, pattern in COUNTERS.items():
        m = re.search(pattern, stdout)
        out[name] = int(m.group(1)) if m else None
    return out


def cache_files(copy, workdir):
    """The entries of the file storage: one file per cached call."""
    cache = Path(copy) / workdir / ".speedupy" / "cache"
    return sum(1 for p in cache.rglob("*") if p.is_file()) if cache.is_dir() else 0


def tree_bytes(path):
    path = Path(path)
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.is_dir() else 0


def image_record(image=IMAGE):
    """The image and what it holds, for the records."""
    image_id = subprocess.run(["docker", "image", "inspect", "-f", "{{.Id}}", image],
                              check=True, capture_output=True, text=True).stdout.strip()
    tool = subprocess.run(["docker", "run", "--rm", image, "pip", "show", "speedupy"],
                          check=True, capture_output=True, text=True).stdout
    tool = " ".join(l.split(": ", 1)[1] for l in tool.splitlines() if l.startswith(("Name:", "Version:")))
    freeze = subprocess.run(["docker", "run", "--rm", image, "cat", "/opt/pip-freeze.txt"],
                            check=True, capture_output=True, text=True).stdout
    return {"image": image, "image_id": image_id, "tool": tool}, freeze


def repo_commit():
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], check=True,
                            capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "experiments", "harness", "docker"],
                                capture_output=True, text=True).stdout.strip())
    return commit, dirty
