"""The processed results of a phase, as far as it has run.

usage: python3 harness/report.py memarch [--mem-arch X] [--storage Y] [--results results]

For each configuration of the phase against no-cache, from the median of the
repetitions recorded so far (the time each script printed, --measure-time):

  RQ1, cold start:       overhead (%) of the cold run of each input;
  RQ2, re-execution:     time reduction (%) of the re-execution of each input;
  RQ3, workload:         time reduction (%) of each order of the five inputs,
                         the workload time being the sum of the medians of its
                         inputs.

Each line summarizes the 45 values (nine experiments, five inputs or orders)
by their quartiles; per-experiment values go to results/reports/<phase>.csv.
Also: the progress, an estimate of the time left, and the disturbed units.
"""

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import configs  # noqa: E402
from experiments import EXPERIMENTS  # noqa: E402

UNITS_PER_EXPERIMENT = 10  # five RQ1/RQ2 units, five RQ3 units


def load(results, cids):
    """{(cid, exp, unit): [record, ...]} of the configurations."""
    out = defaultdict(list)
    for cid in cids:
        for f in sorted((results / "runs" / cid).glob("*/*/rep*.json")):
            rec = json.loads(f.read_text())
            out[(cid, rec["experiment"], rec["unit"])].append(rec)
    return out


def medians(records):
    """{step: median reported time} over the repetitions of one unit."""
    by_step = defaultdict(list)
    for rec in records:
        for s in rec["steps"]:
            if s.get("reported") is not None:
                by_step[s["step"]].append(s["reported"])
    return {k: statistics.median(v) for k, v in by_step.items()}


def quartiles(values):
    if not values:
        return None
    v = sorted(values)
    if len(v) == 1:
        return v[0], v[0], v[0]
    q = statistics.quantiles(v, n=4, method="inclusive")
    return q[0], q[1], q[2]


def build(results, phase, cids, repetitions):
    data = load(results, cids)
    rows, summary = [], {}
    nc = configs.NO_CACHE
    for cid in cids:
        rq1, rq2, rq3 = [], [], []
        for exp in EXPERIMENTS:
            for i in range(5):
                base = medians(data.get((nc, exp.id, f"rq12-in{i + 1}"), [])).get("no-cache")
                m = medians(data.get((cid, exp.id, f"rq12-in{i + 1}"), []))
                if cid == nc or base is None:
                    continue
                if "cold" in m:
                    v = 100 * (m["cold"] - base) / base
                    rq1.append(v)
                    rows.append([cid, exp.id, "RQ1 overhead %", f"input {i + 1}", round(v, 2)])
                if "re-exec" in m:
                    v = 100 * (base - m["re-exec"]) / base
                    rq2.append(v)
                    rows.append([cid, exp.id, "RQ2 reduction %", f"input {i + 1}", round(v, 2)])
            for j in range(5):
                base_m = medians(data.get((nc, exp.id, f"rq3-order{j + 1}"), []))
                m = medians(data.get((cid, exp.id, f"rq3-order{j + 1}"), []))
                if cid == nc or len(base_m) < 5 or len(m) < 5:
                    continue
                base, t = sum(base_m.values()), sum(m.values())
                v = 100 * (base - t) / base
                rq3.append(v)
                rows.append([cid, exp.id, "RQ3 reduction %", f"order {j + 1}", round(v, 2)])
        summary[cid] = {"RQ1": rq1, "RQ2": rq2, "RQ3": rq3}

    expected = len(EXPERIMENTS) * UNITS_PER_EXPERIMENT * repetitions
    done = {cid: sum(len(r) for (c, _, _), r in data.items() if c == cid) for cid in cids}
    walls = [sum(s["wall"] for s in rec["steps"]) for recs in data.values() for rec in recs]
    left = sum(expected - n for n in done.values())
    eta_h = left * statistics.mean(walls) / 3600 if walls else None
    disturbed = sum(1 for recs in data.values() for rec in recs for a in rec.get("attempts", []) if a["disturbed"])
    still = sum(1 for recs in data.values() for rec in recs if rec.get("disturbed"))
    failed = sum(1 for recs in data.values() for rec in recs if not rec.get("ok", True))

    lines = [f"Phase {phase}: {sum(done.values())} of {expected * len(cids)} units recorded "
             f"({repetitions} repetitions planned)."]  # fmt: skip
    if eta_h is not None:
        lines.append(f"Estimated time left: {eta_h:.1f} h ({eta_h / 24:.1f} days), from the mean unit so far.")
    lines.append(f"Disturbed attempts: {disturbed}; units still disturbed after the retries: {still}; failed units: {failed}.")
    lines.append("")
    lines.append("Medians of the repetitions so far, against no-cache; each cell: Q1 / median / Q3 of the values (n).")
    lines.append(f"{'configuration':45s} {'RQ1 overhead %':>24s} {'RQ2 reduction %':>24s} {'RQ3 reduction %':>24s}")
    for cid in cids:
        if cid == nc:
            continue
        cells = []
        for rq in ("RQ1", "RQ2", "RQ3"):
            q = quartiles(summary[cid][rq])
            cells.append(f"{q[0]:.1f} / {q[1]:.1f} / {q[2]:.1f} ({len(summary[cid][rq])})" if q else "-")
        lines.append(f"{cid:45s} {cells[0]:>24s} {cells[1]:>24s} {cells[2]:>24s}")
    lines.append("")
    lines.append("Units recorded per configuration: " + ", ".join(f"{c} {done[c]}/{expected}" for c in cids))

    out = results / "reports" / f"{phase}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["configuration", "experiment", "measure", "input/order", "value"])
        w.writerows(rows)
    return "\n".join(lines) + "\n", out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["memarch", "storage", "retrieval"])
    ap.add_argument("--mem-arch")
    ap.add_argument("--storage")
    ap.add_argument("--repetitions", type=int, default=10)
    ap.add_argument("--results", default=str(common.REPO / "results"))
    a = ap.parse_args()
    text, csv_path = build(Path(a.results).resolve(), a.phase,
                           configs.phase_configs(a.phase, a.mem_arch, a.storage), a.repetitions)
    print(text + f"\nPer experiment: {csv_path}")


if __name__ == "__main__":
    main()
