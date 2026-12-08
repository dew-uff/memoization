"""Check that every experiment runs and that the memoization is correct, before
any timing, and record the reference outputs the timing runs compare against.

usage: python3 harness/validate.py [memarch|storage|retrieval] [--mem-arch X] [--storage Y]
                                   [--input N|all] [--only exp1,exp2] [--jobs 4]
                                   [--results results] [--out DIR]

Without a phase, only the reference configuration (configs.REFERENCE) is
checked. For each experiment and input, from pristine copies of its folder (git
archive of HEAD, so its sources are never touched), in one container per step:

  no-cache: setup, then the script with --exec-mode no-cache. Its output,
            without the elapsed times, is the reference: it is written to
            RESULTS/expected/<experiment>/in<N>.txt (an existing one must
            match), and the timing runs compare every run against it;
  for each configuration with the cache, in a copy of its own: setup, then
  cold:     the script with an empty cache (cold start, RQ1), and
  re-exec:  the script again with the same input (re-execution, RQ2),
            both with --profile.

A configuration passes when every command exits 0, cold and re-exec print the
reference, and the memoization is consistent: re-exec hits the cache whenever
cold cached calls (the Profiler's calls minus those too fast to memoize and the
hits) and, with the file storage, cold left cache files exactly when it cached
calls. An experiment whose calls are all too fast to memoize (-mt) caches
nothing: reported as not memoized, not a failure. A re-exec call that misses
(neither too fast nor a hit), or a re-exec that adds cache files, is a warning.
A hit skips the calls nested in it, so re-exec makes fewer calls than cold.

The checks do not time anything: the runs are not pinned, and --jobs runs
several experiments and inputs at once. The configurations that share a server
run one at a time (the tool's setup empties the server).

Records: DIR (default validation/<UTC time>/) gets the output of every command,
summary.json, summary.md and the image's pip freeze. Exit status 0 when every
check passed.
"""

import argparse
import datetime
import json
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import configs  # noqa: E402
import servers  # noqa: E402
from experiments import EXPERIMENTS  # noqa: E402

SERVER_LOCK = threading.Lock()  # one configuration with a server at a time


def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


def step(copy, exp, label, name, command, out_dir):
    code, stdout, stderr, wall, _ = common.docker_run(copy, exp.workdir, command, pin=False)
    (out_dir / f"{label}.{name}.out").write_text(stdout)
    (out_dir / f"{label}.{name}.err").write_text(stderr)
    return code, stdout, round(wall, 1)


def check_config(exp, i, cid, reference, out_dir):
    label = f"{exp.id}-in{i + 1}.{cid}"
    rec = {"config": cid, "steps": {}, "problems": [], "warnings": []}
    opts = configs.options(cid)
    with tempfile.TemporaryDirectory(prefix=f"{exp.id}-in{i + 1}-", dir=out_dir) as copy:
        common.pristine_copy(exp, copy)
        if "memcached" in configs.servers_of(cid):
            servers.flush_memcached()
        code, _, wall = step(copy, exp, label, "setup", common.setup_command(exp, configs.storage_of(cid)), out_dir)
        rec["steps"]["setup"] = {"exit": code, "seconds": wall}
        if code != 0:
            rec["problems"].append(f"setup exited {code}")
            return rec
        outputs = {}
        for name in ("cold", "re-exec"):
            code, stdout, wall = step(copy, exp, label, name, common.script_command(exp, i, opts, ["--profile"]), out_dir)
            rec["steps"][name] = {"exit": code, "seconds": wall, "profile": common.counters(stdout),
                                  "cache_files": common.cache_files(copy, exp.workdir)}
            if code != 0:
                rec["problems"].append(f"{name} exited {code} (see {label}.{name}.err)")
                return rec
            outputs[name] = stdout
    for name in ("cold", "re-exec"):
        if common.masked(outputs[name]) != reference:
            rec["problems"].append(f"{name} prints something other than no-cache")

    cold, reexec = rec["steps"]["cold"]["profile"], rec["steps"]["re-exec"]["profile"]
    if None in cold.values() or None in reexec.values():
        rec["problems"].append("no Profiler block in the output")
        return rec
    cached = cold["calls"] - cold["too_fast"] - cold["hits"]
    rec["memoized"] = cached > 0
    if configs.storage_of(cid) == "file":
        files_cold = rec["steps"]["cold"]["cache_files"]
        files_reexec = rec["steps"]["re-exec"]["cache_files"]
        if (cached > 0) != (files_cold > 0):
            rec["problems"].append(f"cold cached {cached} calls but left {files_cold} cache files")
        if files_reexec != files_cold:
            rec["warnings"].append(f"re-exec added {files_reexec - files_cold} cache files")
    if cached > 0 and not reexec["hits"]:
        rec["problems"].append("cold cached calls, but re-exec had no cache hit")
    elif cached > 0 and reexec["hits"] < reexec["calls"] - reexec["too_fast"]:
        missed = reexec["calls"] - reexec["too_fast"] - reexec["hits"]
        rec["warnings"].append(f"re-exec missed {missed} cacheable calls")
    return rec


def validate(exp, i, cids, results, out_dir):
    label = f"{exp.id}-in{i + 1}"
    record = {"experiment": exp.id, "input": i + 1, "args": exp.inputs[i], "no_cache": {}, "configs": [], "problems": []}
    with tempfile.TemporaryDirectory(prefix=f"{label}-", dir=out_dir) as copy:
        common.pristine_copy(exp, copy)
        code, _, wall = step(copy, exp, f"{label}.no-cache", "setup", common.setup_command(exp, "file"), out_dir)
        if code == 0:
            code, stdout, wall = step(copy, exp, f"{label}.no-cache", "run",
                                      common.script_command(exp, i, None), out_dir)  # fmt: skip
        record["no_cache"] = {"exit": code, "seconds": wall}
    if code != 0:
        record["problems"].append(f"no-cache exited {code}")
        return record
    reference = common.masked(stdout)
    expected = results / "expected" / exp.id / f"in{i + 1}.txt"
    if expected.exists():
        if expected.read_text().splitlines() != reference:
            record["problems"].append(f"no-cache prints something other than {expected}")
            return record
    else:
        expected.parent.mkdir(parents=True, exist_ok=True)
        expected.write_text("\n".join(reference) + "\n")
    for cid in cids:
        if cid == configs.NO_CACHE:
            continue
        if configs.servers_of(cid):
            with SERVER_LOCK:
                rec = check_config(exp, i, cid, reference, out_dir)
        else:
            rec = check_config(exp, i, cid, reference, out_dir)
        record["configs"].append(rec)
    return record


def summary_md(records, meta):
    lines = [
        "# Validation of the experiments image",
        "",
        f"- Image: `{meta['image']}` ({meta['image_id']})",
        f"- Memoization tool: {meta['tool']}",
        f"- Servers: {', '.join(meta['servers'].values()) or 'none'}",
        f"- Repository commit: `{meta['commit']}` (the experiments are copied from it)"
        + (", working tree modified" if meta["dirty"] else ""),
        f"- Started: {meta['started']}, finished: {meta['finished']}",
        "",
        "| Experiment | Input | Configuration | cold (s) | re-exec (s) | calls (cold) | too fast | hits (re-exec) | memoized | Result |",
        "| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :--- |",
    ]
    for r in records:
        if r["problems"] and not r["configs"]:
            lines.append(f"| {r['experiment']} | {r['input']} | no-cache | | | | | | | FAIL: {'; '.join(r['problems'])} |")
        for c in r["configs"]:
            s = c["steps"]
            pc, pr = s.get("cold", {}).get("profile", {}), s.get("re-exec", {}).get("profile", {})
            result = "pass" if not c["problems"] else "FAIL: " + "; ".join(c["problems"])
            if c["warnings"]:
                result += " (" + "; ".join(c["warnings"]) + ")"
            lines.append(
                f"| {r['experiment']} | {r['input']} | {c['config']} | {s.get('cold', {}).get('seconds', '')} "
                f"| {s.get('re-exec', {}).get('seconds', '')} | {pc.get('calls', '')} | {pc.get('too_fast', '')} "
                f"| {pr.get('hits', '')} | {'yes' if c.get('memoized') else 'no'} | {result} |"
            )
    lines += ["", "Seconds are wall-clock times of whole containers, unpinned and possibly in parallel: not timings."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", nargs="?", choices=["memarch", "storage", "retrieval"])
    ap.add_argument("--mem-arch")
    ap.add_argument("--storage")
    ap.add_argument("--input", default="1", help="1 to 5, or all (default: 1, the lightest)")
    ap.add_argument("--only", help="experiment ids, comma-separated")
    ap.add_argument("--jobs", type=int, default=1, help="experiments and inputs checked at once")
    ap.add_argument("--results", default=str(common.REPO / "results"))
    ap.add_argument("--out", help="records directory (default: validation/<UTC time>/)")
    a = ap.parse_args()

    started = utcnow()
    cids = configs.phase_configs(a.phase, a.mem_arch, a.storage) if a.phase else [configs.NO_CACHE, configs.REFERENCE]
    out_dir = Path(a.out) if a.out else common.REPO / "validation" / started.strftime("%Y-%m-%dT%H%M%SZ")
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    results = Path(a.results).resolve()
    inputs = range(5) if a.input == "all" else [int(a.input) - 1]
    chosen = [e for e in EXPERIMENTS if not a.only or e.id in a.only.split(",")]

    image, freeze = common.image_record()
    (out_dir / "pip-freeze.txt").write_text(freeze)
    commit, dirty = common.repo_commit()
    needed = sorted({s for cid in cids for s in configs.servers_of(cid)})
    for s in needed:
        servers.start(s)
    records = []
    try:
        tasks = [(exp, i) for exp in chosen for i in inputs]
        with ThreadPoolExecutor(max_workers=a.jobs) as pool:
            futures = [pool.submit(validate, exp, i, cids, results, out_dir) for exp, i in tasks]
            for fut in futures:
                r = fut.result()
                records.append(r)
                bad = r["problems"] + [f"{c['config']}: {p}" for c in r["configs"] for p in c["problems"]]
                warn = [f"{c['config']}: {w}" for c in r["configs"] for w in c["warnings"]]
                state = "pass" if not bad else "FAIL " + "; ".join(bad)
                print(f"{r['experiment']} input {r['input']}: {state}" + (f" ({'; '.join(warn)})" if warn else ""), flush=True)
    finally:
        versions = servers.versions()
        for s in needed:
            servers.stop(s)

    meta = {**image, "servers": versions, "commit": commit, "dirty": dirty, "configs": cids,
            "started": started.isoformat(timespec="seconds"), "finished": utcnow().isoformat(timespec="seconds")}
    (out_dir / "summary.json").write_text(json.dumps({"meta": meta, "records": records}, indent=1))
    (out_dir / "summary.md").write_text(summary_md(records, meta))
    failed = sum(1 for r in records if r["problems"] or any(c["problems"] for c in r["configs"]))
    print(f"{len(records) - failed}/{len(records)} experiment inputs passed; {out_dir / 'summary.md'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
