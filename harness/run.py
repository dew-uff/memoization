"""The timing runs of the evaluation, one phase at a time.

usage:
  python3 harness/run.py memarch                                   # phase 1
  python3 harness/run.py storage --mem-arch 2-dict-fast            # phase 2
  python3 harness/run.py retrieval --mem-arch 2-dict-fast --storage file   # phase 3
options: [--repetitions 10] [--rest 600] [--retries 2] [--only exp1,exp2]
         [--results results] [--dry-run] [--no-lock]

The machine must be prepared first (sudo lock start, sudo lock tune apply):
the runs go to the CPUs of `lock tune cpus`, the harness, the Docker daemon and
the servers to those of `lock tune cpus --rest`. `lock tune status` is recorded
at the start of each repetition and checked before and after every unit; if
the preparation is lost (the reservation ended, a reboot), the unit is not
recorded and the phase stops, so that the same command resumes it later.

A phase runs its configurations (harness/configs.py) over the nine experiments
(harness/experiments.py), in units, each from a pristine copy of the
experiment's folder (git archive of HEAD) and in containers of the image:

  RQ1/RQ2, one unit per input: the tool's setup, then the cold start and the
           re-execution of that input (no-cache: one run of the input);
  RQ3,     one unit per order of the five inputs: the setup, then the five
           inputs in that order, the cache kept between them (no-cache too).

The orders of RQ3 are those of the first run of the evaluation: ascending
computing effort, descending, and three fixed random orders, so the ten
repetitions are ten runs of the same trials.

Order: for each repetition, for each experiment, the configurations in an order
rotated by one at each repetition, and for each configuration its ten units.
With --rest S, the harness waits S seconds before each repetition that still
has units to run, so that the disk settles; each record keeps the rest it came
after.

Every unit's record is results/runs/<configuration>/<experiment>/<unit>/repNN.json:
the time each run printed (--measure-time, the time the evaluation reports),
the wall time of its container, its exit status, the size of the cache it left,
and the interference sampled while it ran. A record that exists is not run
again: the same command resumes a phase, and a configuration an earlier phase
measured (the approach it chose, and no-cache) is not run again either.

Interference: every second, the busy time of the CPUs, the frequency and the
thermal-throttle counters of the run CPU, and the CPU time of other users'
processes. A unit counts as disturbed past the thresholds of DISTURBED, and
runs again, up to --retries more times; every attempt is kept.
"""

import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import configs  # noqa: E402
import notify  # noqa: E402
import servers  # noqa: E402
from experiments import EXPERIMENTS  # noqa: E402

# Orders of the five inputs in RQ3 (indexes into Experiment.inputs).
RQ3_ORDERS = [
    [0, 1, 2, 3, 4],  # ascending computing effort
    [4, 3, 2, 1, 0],  # descending
    [1, 2, 4, 3, 0],  # the three random orders of the first run
    [0, 3, 2, 1, 4],
    [1, 4, 3, 0, 2],
]
DISTURBED = {
    "foreign_cpus_mean": 0.5,  # CPUs used by other users' processes, on average
    "foreign_on_run_cpu_fraction": 0.02,  # busy time of the run CPU that was not the runs', over the wall time
    "foreign_on_run_cpu_floor_s": 1.0,
    "throttled": True,  # any thermal throttling of the run CPU
}
SAMPLE_S = 1.0
SCAN_EVERY = 5


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def log(*args):
    print(utcnow(), *args, flush=True)


def read(path, default=None):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    # on disk before it gets its final name: after a power cut, a record is whole or absent
    with tmp.open("w") as f:
        f.write(json.dumps(data, indent=1))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    folder = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(folder)
    finally:
        os.close(folder)


# ------------------------------------------------------------------ interference


def cpu_times():
    """{cpu: (busy, total)} in clock ticks, from /proc/stat"""
    out = {}
    with open("/proc/stat") as f:
        for line in f:
            if line.startswith("cpu") and line[3].isdigit():
                name, *vals = line.split()
                vals = [int(v) for v in vals[:8]]
                out[int(name[3:])] = (sum(vals) - vals[3] - vals[4], sum(vals))
    return out


def foreign_ticks():
    """{pid: (comm, ticks)} of the processes of other users (no names: uid only),
    kernel threads left out: they are the system's, not a user competing."""
    me, out = os.getuid(), {}
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            if os.stat(f"/proc/{entry}").st_uid == me:
                continue
            with open(f"/proc/{entry}/stat") as f:
                head, tail = f.read().rsplit(")", 1)
            fields = tail.split()
            if entry == "2" or fields[1] == "2":  # kernel threads (kthreadd and its children)
                continue
            out[int(entry)] = (head.split("(", 1)[1], int(fields[11]) + int(fields[12]))
        except (OSError, IndexError, ValueError):
            continue
    return out


def throttles(cpu):
    base = Path(f"/sys/devices/system/cpu/cpu{cpu}/thermal_throttle")
    return {k: int(read(base / f"{k}_throttle_count", "0")) for k in ("core", "package")}


class Sampler(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.done = threading.Event()
        self.freqs, self.busy = [], {}
        self.foreign, self.top = 0, {}
        self.cpu0, self.thr0 = cpu_times(), throttles(common.RUN_CPU)
        self.procs0 = foreign_ticks()
        self.error = None

    def run(self):
        try:
            n, last, procs = 0, self.cpu0, self.procs0
            while not self.done.wait(SAMPLE_S):
                n += 1
                f = read(f"/sys/devices/system/cpu/cpu{common.RUN_CPU}/cpufreq/scaling_cur_freq")
                if f:
                    self.freqs.append(int(f))
                if n % SCAN_EVERY == 0:
                    now = foreign_ticks()
                    for pid, (comm, ticks) in now.items():
                        before = procs.get(pid)
                        used = ticks - (before[1] if before and before[0] == comm else 0)
                        if used > 0:
                            self.foreign += used
                            self.top[comm] = self.top.get(comm, 0) + used
                    procs = now
        except Exception as exc:  # noqa: BLE001 (a dead sampler must not go unnoticed)
            self.error = repr(exc)

    def summary(self, wall, own_cpu):
        """own_cpu: the CPU time of the unit's commands (their `times`)."""
        self.done.set()
        self.join()
        hz = os.sysconf("SC_CLK_TCK")
        now = cpu_times()
        busy = {c: round((now[c][0] - self.cpu0[c][0]) / hz / max(wall, 1e-9), 3) for c in now}
        thr = {k: v - self.thr0[k] for k, v in throttles(common.RUN_CPU).items()}
        freqs = sorted(self.freqs)
        foreign = self.foreign / hz / max(wall, 1e-9)
        run_busy_s = (now[common.RUN_CPU][0] - self.cpu0[common.RUN_CPU][0]) / hz
        on_run_cpu = run_busy_s - own_cpu
        s = {
            "run_cpu": common.RUN_CPU,
            "busy_per_cpu": busy,  # fraction of the wall time each CPU was busy
            "freq_khz": {"min": freqs[0], "median": freqs[len(freqs) // 2], "max": freqs[-1]} if freqs else None,
            "max_khz": int(read(f"/sys/devices/system/cpu/cpu{common.RUN_CPU}/cpufreq/scaling_max_freq", "0")),
            "throttle": thr,
            "foreign_cpus_mean": round(foreign, 3),
            "run_cpu_busy_s": round(run_busy_s, 3),
            "own_cpu_s": round(own_cpu, 3),
            "foreign_on_run_cpu_s": round(on_run_cpu, 3),
            "top_foreign": sorted(((k, round(v / hz, 2)) for k, v in self.top.items()), key=lambda kv: -kv[1])[:5],
            "thresholds": DISTURBED,
            "sampler_error": self.error,
        }
        reasons = []
        if DISTURBED["throttled"] and any(thr.values()):
            reasons.append(f"throttled {thr}")
        if foreign > DISTURBED["foreign_cpus_mean"]:
            reasons.append(f"{foreign:.2f} CPUs used by other users")
        limit = max(DISTURBED["foreign_on_run_cpu_floor_s"], DISTURBED["foreign_on_run_cpu_fraction"] * wall)
        if on_run_cpu > limit:
            reasons.append(f"{on_run_cpu:.2f} s of other work on the run CPU")
        return s, reasons


def machine():
    cpu = Path("/sys/devices/system/cpu")
    return {
        "cpu_model": next((l.split(":", 1)[1].strip() for l in read("/proc/cpuinfo", "").splitlines()
                           if l.startswith("model name")), None),
        "cpu_count": os.cpu_count(),
        "kernel": platform.release(),
        "governor": read(cpu / f"cpu{common.RUN_CPU}/cpufreq/scaling_governor"),
        "no_turbo": read(cpu / "intel_pstate/no_turbo"),
        "smt": read(cpu / "smt/active"),
        "sibling_of_run_cpu": read(cpu / f"cpu{common.RUN_CPU}/topology/thread_siblings_list"),
        "mem_total_kb": next((int(l.split()[1]) for l in read("/proc/meminfo", "").splitlines()
                              if l.startswith("MemTotal")), None),
        "cpus": {"run": common.RUN_CPUS, "harness_docker_servers": common.REST_CPUS},
        "env": common.ENV,
    }  # fmt: skip


# ------------------------------------------------------------------ units


ONLY_UNITS = None


def units(exp):
    """(unit name, kind, input indexes) of an experiment, in their run order."""
    out = [(f"rq12-in{i + 1}", "rq12", [i]) for i in range(len(exp.inputs))]
    out += [(f"rq3-order{j + 1}", "rq3", order) for j, order in enumerate(RQ3_ORDERS)]
    return [u for u in out if ONLY_UNITS is None or u[0] in ONLY_UNITS]


def unit_steps(cid, exp, kind, inputs):
    """(step name, input index, command) of a unit, after the setup."""
    opts = configs.options(cid)
    if kind == "rq12":
        (i,) = inputs
        if opts is None:
            return [("no-cache", i, common.script_command(exp, i, None))]
        return [("cold", i, common.script_command(exp, i, opts)),
                ("re-exec", i, common.script_command(exp, i, opts))]  # fmt: skip
    return [(f"input{i + 1}", i, common.script_command(exp, i, opts)) for i in inputs]


def expected_output(results, exp, i):
    """The output of no-cache for that input, as the validation recorded it."""
    path = results / "expected" / exp.id / f"in{i + 1}.txt"
    if not path.exists():
        raise SystemExit(f"{path} is missing: run the validation of all inputs first "
                         f"(python3 harness/validate.py --input all --results {results})")
    return common.read_expected(path)


def run_unit(cid, exp, unit, kind, inputs, work, results):
    copy = Path(tempfile.mkdtemp(prefix=f"{exp.id}-{unit}-", dir=work))
    try:
        common.pristine_copy(exp, copy)
        if "memcached" in configs.servers_of(cid):
            servers.flush_memcached()
        sampler = Sampler()
        sampler.start()
        started, t0 = utcnow(), time.monotonic()
        code, out, err, wall, cpu = common.docker_run(copy, exp.workdir, common.setup_command(exp, configs.storage_of(cid)))
        steps = [{"step": "setup", "exit": code, "wall": round(wall, 3), "cpu": cpu, "stderr": err[-2000:]}]
        problems = [] if code == 0 else [f"setup exited {code}"]
        if code == 0:
            for step, i, command in unit_steps(cid, exp, kind, inputs):
                code, out, err, wall, cpu = common.docker_run(copy, exp.workdir, command)
                time_ = common.reported(out)
                same = common.masked(out) == expected_output(results, exp, i)
                steps.append({
                    "step": step, "input": i + 1, "args": exp.inputs[i], "exit": code,
                    "reported": time_, "wall": round(wall, 3), "cpu": cpu,
                    "output_as_no_cache": same,
                    "cache_bytes": common.tree_bytes(copy / exp.workdir / ".speedupy"),
                    "stdout": out[-2000:], "stderr": err[-2000:],
                })  # fmt: skip
                if code != 0:
                    problems.append(f"{step} exited {code}")
                elif time_ is None:
                    problems.append(f"{step} printed no TOTAL EXECUTION TIME")
                elif not same:
                    problems.append(f"{step} printed something other than no-cache")
                if problems:
                    break
        own = sum(s["cpu"] or 0 for s in steps)
        interference, reasons = sampler.summary(time.monotonic() - t0, own)
        return {"config": cid, "experiment": exp.id, "unit": unit, "kind": kind, "started_at": started,
                "steps": steps, "ok": not problems, "problems": problems,
                "interference": interference, "disturbed": reasons}  # fmt: skip
    finally:
        shutil.rmtree(copy, ignore_errors=True)


# ------------------------------------------------------------------ the phase


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["memarch", "storage", "retrieval"])
    ap.add_argument("--mem-arch", help="the memory architecture phase 1 chose (phases 2 and 3)")
    ap.add_argument("--storage", help="the storage phase 2 chose (phase 3)")
    ap.add_argument("--repetitions", type=int, default=10)
    ap.add_argument("--rest", type=int, default=600, help="seconds before each repetition with units left")
    ap.add_argument("--retries", type=int, default=2, help="more attempts of a disturbed unit")
    ap.add_argument("--only", help="experiment ids, comma-separated (trying the harness)")
    ap.add_argument("--units", help="unit names, comma-separated, e.g. rq12-in1 (trying the harness)")
    ap.add_argument("--results", default=str(common.REPO / "results"))
    ap.add_argument("--dry-run", action="store_true", help="show what would run and stop")
    ap.add_argument("--no-lock", action="store_true", help="no machine preparation: fixed CPUs (trying the harness)")
    a = ap.parse_args()

    global ONLY_UNITS
    ONLY_UNITS = set(a.units.split(",")) if a.units else None
    cids = configs.phase_configs(a.phase, a.mem_arch, a.storage)
    exps = [e for e in EXPERIMENTS if not a.only or e.id in a.only.split(",")]
    results = Path(a.results).resolve()
    runs = results / "runs"

    def path(rep, cid, exp, unit):
        return runs / cid / exp.id / unit / f"rep{rep:02d}.json"

    plan = [(rep, cid, exp, u) for rep in range(1, a.repetitions + 1) for exp in exps
            for cid in cids for u in units(exp)]  # fmt: skip
    left = [p for p in plan if not path(p[0], p[1], p[2], p[3][0]).exists()]
    log(f"phase {a.phase}: {len(cids)} configurations ({', '.join(cids)}), {len(exps)} experiments, "
        f"{a.repetitions} repetitions: {len(left)} of {len(plan)} units to run")  # fmt: skip
    if a.dry_run:
        for cid in cids:
            n = sum(1 for p in left if p[1] == cid)
            log(f"  {cid}: {n} units left" + (" (measured by an earlier phase)" if n == 0 else ""))
        return

    if not a.no_lock:
        common.use_lock()
    os.sched_setaffinity(0, common.cpu_list(common.REST_CPUS))
    log(f"runs on CPU {common.RUN_CPUS}; harness, Docker and servers on {common.REST_CPUS}; "
        f"{common.pin_docker_daemon(common.REST_CPUS)} Docker processes pinned")  # fmt: skip
    image, freeze = common.image_record()
    commit, dirty = common.repo_commit()
    needed = sorted({s for cid in cids for s in configs.servers_of(cid)})
    work = common.REPO / "work"
    work.mkdir(exist_ok=True)
    for s in needed:
        log(f"starting {s}")
        servers.start(s, cpu=common.REST_CPUS)
    stamp = utcnow().replace(":", "")
    write_json(results / "phases" / f"{a.phase}-{stamp}.json", {
        "phase": a.phase, "choices": {"mem_arch": a.mem_arch, "storage": a.storage}, "configs": cids,
        "experiments": [e.id for e in exps], "repetitions": a.repetitions, "rest_s": a.rest,
        "retries": a.retries, "rq3_orders": RQ3_ORDERS, "options": {c: configs.options(c) for c in cids},
        "image": image, "servers": servers.versions(), "repository": {"commit": commit, "dirty": dirty},
        "machine": machine(), "started_at": utcnow(), "argv": sys.argv[1:],
    })  # fmt: skip
    (results / "phases" / f"{a.phase}-{stamp}.pip-freeze.txt").write_text(freeze)
    tune_log = results / "phases" / f"{a.phase}-{stamp}.lock-tune-status.txt"

    def prepared(when):
        """Whether the machine is still prepared; if not, the phase stops."""
        if a.no_lock:
            return True
        code, text = common.lock_tune_status()
        if code == 0:
            return True
        msg = (f"Phase {a.phase} stopped: the machine is no longer prepared ({when}); "
               f"`lock tune status` says:\n{text}\nRenew the reservation and the preparation "
               f"(sudo lock start/extend, sudo lock tune apply), then run the same command again.")
        log(msg)
        notify.send_report(results, a.phase, cids, a.repetitions, f"FAILURE, phase {a.phase} stopped: machine not prepared", msg)
        raise SystemExit(1)

    failures = 0
    expected_output(results, exps[0], 0)  # fail now, not hours later, if the validation did not run
    try:
        for rep in range(1, a.repetitions + 1):
            todo = [p for p in left if p[0] == rep]
            if not todo:
                continue
            if a.rest:
                log(f"repetition {rep}: {len(todo)} units left; resting {a.rest} s")
                time.sleep(a.rest)
            if not a.no_lock:
                with tune_log.open("a") as f:
                    f.write(f"# repetition {rep}, {utcnow()}, `lock status` and `lock tune status`\n")
                    f.write(subprocess.run(["lock", "status"], capture_output=True, text=True).stdout)
                    f.write(common.lock_tune_status()[1] + "\n")
            k = (rep - 1) % len(cids)
            for exp in exps:
                for cid in cids[k:] + cids[:k]:
                    for unit, kind, inputs in units(exp):
                        target = path(rep, cid, exp, unit)
                        if target.exists():
                            continue
                        attempts = []
                        for attempt in range(1 + a.retries):
                            prepared(f"before {exp.id} {cid} {unit}, repetition {rep}")
                            common.pin_docker_daemon(common.REST_CPUS)
                            rec = run_unit(cid, exp, unit, kind, inputs, work, results)
                            prepared(f"after {exp.id} {cid} {unit}, repetition {rep}; that unit is not recorded")
                            attempts.append({k2: rec[k2] for k2 in ("started_at", "ok", "disturbed")})
                            if not rec["disturbed"] or not rec["ok"] or attempt == a.retries:
                                break
                            log(f"{cid} {exp.id} {unit} rep {rep}: disturbed ({'; '.join(rec['disturbed'])}), again")
                        rec.update(repetition=rep, attempts=attempts, rest_s=a.rest)
                        write_json(target, rec)
                        times = " ".join(f"{s['step']}={s['reported']:.2f}" for s in rec["steps"]
                                         if s.get("reported") is not None)  # fmt: skip
                        flag = "" if rec["ok"] else " FAILED: " + "; ".join(rec["problems"])
                        flag += " STILL DISTURBED" if rec["disturbed"] else ""
                        log(f"rep {rep} {exp.id} {cid} {unit}: {times}{flag}")
                        if not rec["ok"]:
                            failures += 1
                            msg = (f"Phase {a.phase} stopped at repetition {rep}: {exp.id} {cid} {unit} "
                                   f"failed ({'; '.join(rec['problems'])}). Record: {target}")
                            log(msg)
                            notify.send_report(results, a.phase, cids, a.repetitions, f"FAILURE, phase {a.phase} stopped", msg)
                            raise SystemExit(1)
            notify.send_report(results, a.phase, cids, a.repetitions, f"phase {a.phase}, repetition {rep} done")
    except KeyboardInterrupt:
        log("interrupted; the same command resumes")
        sys.exit(2)
    finally:
        for s in needed:
            servers.stop(s)
    log(f"phase {a.phase}: done")
    notify.send_report(results, a.phase, cids, a.repetitions, f"phase {a.phase} finished")


if __name__ == "__main__":
    main()
