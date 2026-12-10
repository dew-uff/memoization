"""The statistical analysis of a phase, from the timing records, as the article does it.

usage: python3 analysis/analyze.py memarch [--mem-arch X] [--storage Y] [--results results] [--out FILE]

Runs inside the experiments image (it has NumPy, SciPy and statsmodels; the
host needs only Docker): without SciPy on the host, the script runs itself
again in a container of the image, the repository mounted read-only.

Data. For each configuration of the phase, from results/runs: the median of the
repetitions of each run (the time the script printed). RQ1 is the cold start
of each experiment and input, RQ2 its re-execution, both against the no-cache
run of that input; RQ3 is each order of the five inputs, its time the sum of
the medians of its inputs. So each RQ has 45 paired values per configuration
(nine experiments, five inputs or orders), in the order of the article's
notebook (experiment by experiment, inputs or orders 1 to 5). A pair missing in
any configuration (a phase still running) is left out of every configuration.

Statistics. The functions of the notebook of the first evaluation
(Analise_Estatistica_Oficial.ipynb), with the same libraries: Shapiro-Wilk on
every pairwise difference; Friedman on the raw times, with Kendall's W =
chi2 / (n (k - 1)); Wilcoxon signed-rank on every pairwise difference, Holm's
correction over all pairs (statsmodels' multipletests), alpha = 0.05;
rank-biserial effect size, thresholds 0.1 / 0.3 / 0.5 (Cohen, 1988); average
rank with ties ranked min (lower = faster); the descriptive statistics of
overhead (RQ1) and time reduction (RQ2, RQ3) against no-cache, with their
LaTeX rows. Effect sizes are printed as the article's tables: lower triangle,
positive when the row approach was faster in most executions, significant
ones marked with *.

Choice. Last, the choice the agreed hierarchy suggests among the approaches
with the cache (no-cache excluded): significant differences first, then effect
size, then average rank, then the median time; RQ3 decides, and RQ1 and RQ2,
in that order, break a tie. It is a suggestion, printed with its reasoning:
the choice is the authors'.
"""

import argparse
import importlib.util
import io
import subprocess
import sys
from contextlib import redirect_stdout
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "harness"))
import configs  # noqa: E402
import report  # noqa: E402
from experiments import EXPERIMENTS  # noqa: E402

IMAGE = "memoization-experiments:py3.13"
ALPHA = 0.05
SHORT = {  # the article's abbreviations
    "no-cache": "NC",
    "0-dict": "NDS",
    "2-dict-fast": "2OHT",
    "memcached-wb": "MCWB",
    "file": "File",
    "sqlite": "SQLite",
    "redis": "Redis",
    "mongo-gridfs": "Mongo",
    "mysql": "MySQL",
    "lazy": "LS",
    "function": "FS",
    "eager": "ES",
}


def in_docker(a):
    """Run this script again in a container of the image, the results mounted at /results."""
    argv = [a.phase] + [x for k, v in (("--mem-arch", a.mem_arch), ("--storage", a.storage)) if v for x in (k, v)]
    mounts = ["-v", f"{REPO}:/repo:ro", "-v", f"{Path(a.results).resolve()}:/results"]
    if a.out:
        out = Path(a.out).resolve()
        mounts += ["-v", f"{out.parent}:/out"]
        argv += ["--out", f"/out/{out.name}"]
    cmd = ["docker", "run", "--rm", *mounts, "-w", "/repo", IMAGE,
           "python", "analysis/analyze.py", *argv, "--results", "/results"]  # fmt: skip
    sys.exit(subprocess.run(cmd).returncode)


def label(cid, phase):
    """The approach a configuration stands for in its phase."""
    if cid == configs.NO_CACHE:
        return "NC"
    part = {"memarch": 0, "storage": 1, "retrieval": 2}[phase]
    key = cid.split("+")[part]
    key = key.split("-sequential")[0] if phase == "retrieval" else key
    return SHORT.get(key, key)


# ------------------------------------------------------------------ data


def paired_data(results, cids):
    """{rq: {cid: [45 times]}}, and the (experiment, input/order) of each value."""
    data = report.load(results, cids)
    raw = {"RQ1": {}, "RQ2": {}, "RQ3": {}}
    keys = {"RQ1": [], "RQ2": [], "RQ3": []}
    for exp in EXPERIMENTS:
        for i in range(5):
            m = {c: report.medians(data.get((c, exp.id, f"rq12-in{i + 1}"), [])) for c in cids}
            rq1 = {c: (m[c].get("no-cache") if c == configs.NO_CACHE else m[c].get("cold")) for c in cids}
            rq2 = {c: (m[c].get("no-cache") if c == configs.NO_CACHE else m[c].get("re-exec")) for c in cids}
            for rq, vals in (("RQ1", rq1), ("RQ2", rq2)):
                if all(v is not None for v in vals.values()):
                    keys[rq].append((exp.id, f"input {i + 1}"))
                    for c in cids:
                        raw[rq].setdefault(c, []).append(vals[c])
            m3 = {c: report.medians(data.get((c, exp.id, f"rq3-order{i + 1}"), [])) for c in cids}
            if all(len(v) == 5 for v in m3.values()):
                keys["RQ3"].append((exp.id, f"order {i + 1}"))
                for c in cids:
                    raw["RQ3"].setdefault(c, []).append(sum(m3[c].values()))
    reps = sorted({rec["repetition"] for recs in data.values() for rec in recs})
    return raw, keys, reps


# ------------------------------------------------------------------ the notebook's statistics


def analyse(rq, tests, mode):
    """The notebook's perform_statistical_test, without its plots, returning its numbers."""
    import numpy as np
    from scipy import stats
    from scipy.stats import rankdata, wilcoxon
    from statsmodels.stats.multitest import multipletests

    names = list(tests)
    t = {n: np.asarray(v, dtype=float) for n, v in tests.items()}
    n, k = len(t[names[0]]), len(names)
    diffs = {(a, b): t[a] - t[b] for a, b in combinations(names, 2)}
    out = {"names": names, "n": n, "k": k}

    # 1. Shapiro-Wilk on the pairwise differences
    out["non_normal"] = sum(1 for d in diffs.values() if stats.shapiro(d)[1] < ALPHA)
    out["pairs"] = len(diffs)

    # 2. Friedman on the raw data, with Kendall's W
    chi2, p = stats.friedmanchisquare(*[t[x] for x in names])
    out["friedman"] = (chi2, p, chi2 / (n * (k - 1)))

    # 3. Wilcoxon signed-rank on the differences, Holm over all pairs
    pvals = [wilcoxon(d, alternative="two-sided")[1] for d in diffs.values()]
    reject, corrected, _, _ = multipletests(pvals, alpha=ALPHA, method="holm")
    out["wilcoxon"] = {pair: (pc, bool(r)) for pair, pc, r in zip(diffs, corrected, reject)}

    # 4. Rank-biserial effect size of a - b (positive: a slower, that is b faster)
    def rank_biserial_effect(d):
        d = np.array(d)
        d = d[d != 0]
        ranks = np.argsort(np.argsort(np.abs(d))) + 1
        w_pos, w_neg = np.sum(ranks[d > 0]), np.sum(ranks[d < 0])
        return (w_pos - w_neg) / (w_pos + w_neg)

    out["effect"] = {pair: rank_biserial_effect(d) for pair, d in diffs.items()}

    # 5. Average rank, ties ranked min, lower is better
    data = np.column_stack([t[x] for x in names])
    ranks = np.apply_along_axis(lambda x: rankdata(x, method="min"), 1, data)
    out["avg_rank"] = dict(zip(names, ranks.mean(axis=0)))

    # 6. Descriptive statistics against no-cache (the notebook's overhead_table)
    sign = 1 if mode == "overhead" else -1
    base = t[names[0]]
    desc = {}
    for x in names[1:]:
        diff = sign * (t[x] - base)
        rel = diff / base * 100
        desc[x] = {
            "Minimum": diff.min(), "Median": np.median(diff), "Mean": diff.mean(), "Maximum": diff.max(),
            "Standard deviation": diff.std(ddof=1),
            "First quartile": np.percentile(rel, 25), "Median %": np.median(rel),
            "Third quartile": np.percentile(rel, 75), "Maximum %": rel.max(),
        }  # fmt: skip
    out["desc"] = desc
    out["mode"] = mode
    out["median_time"] = {x: float(np.median(t[x])) for x in names}
    return out


def interpret(r):
    r = abs(r)
    return "negligible" if r < 0.1 else "small" if r < 0.3 else "medium" if r < 0.5 else "large"


def faster(res, a, b):
    """Effect size with b faster when positive (pair stored as (a, b) or (b, a))."""
    if (a, b) in res["effect"]:
        return res["effect"][(a, b)]
    return -res["effect"][(b, a)]


def significant(res, a, b):
    return res["wilcoxon"][(a, b) if (a, b) in res["wilcoxon"] else (b, a)]


def print_rq(rq, res, lab):
    names = res["names"]
    chi2, p, w = res["friedman"]
    print(f"\n{'=' * 78}\n{rq}: n = {res['n']} paired values, k = {res['k']} approaches\n{'=' * 78}")
    print(f"Shapiro-Wilk: {res['non_normal']} of {res['pairs']} pairwise differences not normal (p < {ALPHA}).")
    print(f"Friedman: chi2({res['k'] - 1}) = {chi2:.4f}, p = {p:.4g}, N = {res['n']}; Kendall's W = {w:.3f}.")

    print("\nWilcoxon signed-rank, Holm-corrected p, and rank-biserial effect (positive: second approach faster):")
    for (a, b), (pc, rej) in res["wilcoxon"].items():
        r = res["effect"][(a, b)]
        print(f"  {lab[a]:>6} vs {lab[b]:<6} p = {pc:.4f} {'significant' if rej else 'not significant':16} "
              f"r = {r:+.3f} ({interpret(r)})")  # fmt: skip

    print("\nEffect sizes as the article's table (positive: the row approach was faster in most executions; "
          "* significant):")  # fmt: skip
    print(" " * 8 + "".join(f"{lab[c]:>10}" for c in names[:-1]))
    for i, row in enumerate(names[1:], start=1):
        cells = []
        for col in names[:i]:
            r = faster(res, col, row)
            cells.append(f"{r:+.3f}" + ("*" if significant(res, col, row)[1] else " "))
        print(f"{lab[row]:>8}" + "".join(f"{c:>10}" for c in cells))

    print("\nAverage rank (ties ranked min; 1 = fastest):")
    for x, r in sorted(res["avg_rank"].items(), key=lambda kv: kv[1]):
        print(f"  {lab[x]:>6} {r:.3f}")

    mode = res["mode"]
    absname, relname = ("Absolute overhead (s)", "Relative overhead (%)") if mode == "overhead" else \
                       ("Time saved (s)", "Time reduction (%)")  # fmt: skip
    rows_abs = ["Minimum", "Median", "Mean", "Maximum", "Standard deviation"]
    rows_rel = [("First quartile", "First quartile"), ("Median", "Median %"), ("Third quartile", "Third quartile"),
                ("Maximum", "Maximum %")]  # fmt: skip
    cols = names[1:]
    print(f"\nDescriptive statistics against no-cache ({mode}):")
    print(f"  {'':22}" + "".join(f"{lab[c]:>10}" for c in cols))
    print(f"  {absname}")
    for r in rows_abs:
        print(f"    {r:20}" + "".join(f"{res['desc'][c][r]:>10.1f}" for c in cols))
    print(f"  {relname}")
    for shown, key in rows_rel:
        print(f"    {shown:20}" + "".join(f"{res['desc'][c][key]:>10.1f}" for c in cols))
    if mode == "time_reduction":
        print("    Median speedup      " + "".join(f"{1 / (1 - res['desc'][c]['Median %'] / 100):>9.2f}x" for c in cols))
    print("\n  % LaTeX rows")
    print(f"  \\multicolumn{{{len(cols) + 1}}}{{l}}{{\\textit{{{absname.replace('%', chr(92) + '%')}}}}} \\\\")
    for r in rows_abs:
        print(f"  {r} & " + " & ".join(f"{res['desc'][c][r]:.1f}" for c in cols) + r" \\")
    print(r"  \midrule")
    print(f"  \\multicolumn{{{len(cols) + 1}}}{{l}}{{\\textit{{{relname.replace('%', chr(92) + '%')}}}}} \\\\")
    for shown, key in rows_rel:
        print(f"  {shown} & " + " & ".join(f"{res['desc'][c][key]:.1f}" for c in cols) + r" \\")
    print(r"  \midrule")


# ------------------------------------------------------------------ the choice


def choose(results_by_rq, candidates, lab):
    """The approach the hierarchy suggests, and the reasoning, line by line."""
    why = []
    tied = list(candidates)
    for rq in ("RQ3", "RQ1", "RQ2"):
        res = results_by_rq[rq]
        if len(tied) == 1:
            break
        why.append(f"{rq}, among {', '.join(lab[c] for c in tied)}:")
        # 1. significant differences: wins minus losses against the other candidates
        score = {}
        for c in tied:
            s = 0
            for o in tied:
                if o != c and significant(res, c, o)[1]:
                    s += 1 if faster(res, o, c) > 0 else -1
            score[c] = s
        best = max(score.values())
        kept = [c for c in tied if score[c] == best]
        why.append("  significant wins minus losses: " + ", ".join(f"{lab[c]} {score[c]:+d}" for c in tied)
                   + (f" -> {', '.join(lab[c] for c in kept)}" if len(kept) < len(tied) else " (no separation)"))
        tied = kept
        if len(tied) == 1:
            break
        # 2. effect size: an approach whose effect against every other is at least small and in its favour
        favour = {c: min(faster(res, o, c) for o in tied if o != c) for c in tied}
        winners = [c for c in tied if favour[c] >= 0.1]
        why.append("  smallest effect in its favour against the others: "
                   + ", ".join(f"{lab[c]} {favour[c]:+.3f}" for c in tied)
                   + (f" -> {lab[winners[0]]} (at least small against every other)" if winners else
                      " (none at least small against every other: no separation)"))  # fmt: skip
        if winners:
            tied = winners[:1]
            break
        # 3. average rank
        ranks = {c: round(res["avg_rank"][c], 3) for c in tied}
        best = min(ranks.values())
        kept = [c for c in tied if ranks[c] == best]
        why.append("  average rank: " + ", ".join(f"{lab[c]} {ranks[c]:.3f}" for c in tied)
                   + f" -> {', '.join(lab[c] for c in kept)}")
        tied = kept
        if len(tied) == 1:
            break
        # 4. descriptive: the median time
        med = {c: res["median_time"][c] for c in tied}
        best = min(med.values())
        kept = [c for c in tied if med[c] == best]
        why.append("  median time (s): " + ", ".join(f"{lab[c]} {med[c]:.2f}" for c in tied)
                   + f" -> {', '.join(lab[c] for c in kept)}")
        tied = kept
    return tied, why


# ------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["memarch", "storage", "retrieval"])
    ap.add_argument("--mem-arch")
    ap.add_argument("--storage")
    ap.add_argument("--results", default=str(REPO / "results"))
    ap.add_argument("--out", help="also write the report here (default: results/reports/analysis-<phase>.txt)")
    a = ap.parse_args()
    if importlib.util.find_spec("scipy") is None:
        in_docker(a)

    cids = configs.phase_configs(a.phase, a.mem_arch, a.storage)
    lab = {c: label(c, a.phase) for c in cids}
    raw, keys, reps = paired_data(Path(a.results), cids)
    buf = io.StringIO()
    with redirect_stdout(buf):
        print(f"Statistical analysis of phase {a.phase}: " + ", ".join(f"{lab[c]} = {c}" for c in cids))
        print(f"Repetitions recorded: {', '.join(map(str, reps)) or 'none'} (each value: the median over them).")
        complete = {rq: len(keys[rq]) for rq in keys}
        print("Paired values: " + ", ".join(f"{rq} {n}/45" for rq, n in complete.items())
              + ("" if all(n == 45 for n in complete.values()) else "  (PARTIAL: a phase still running)"))
        results_by_rq = {}
        for rq, mode in (("RQ1", "overhead"), ("RQ2", "time_reduction"), ("RQ3", "time_reduction")):
            if complete[rq] < 6:
                print(f"\n{rq}: only {complete[rq]} paired values, too few to analyse.")
                continue
            tests = {c: raw[rq][c] for c in cids}
            results_by_rq[rq] = analyse(rq, tests, mode)
            print_rq(rq, results_by_rq[rq], lab)
        print(f"\n{'=' * 78}\nSuggested choice (the hierarchy agreed for the evaluation; the choice is the authors')")
        print("=" * 78)
        if len(results_by_rq) == 3:
            chosen, why = choose(results_by_rq, [c for c in cids if c != configs.NO_CACHE], lab)
            print("\n".join(why))
            print(f"\n-> {', '.join(f'{lab[c]} ({c})' for c in chosen)}"
                  + ("" if len(chosen) == 1 else "  (still tied: the authors decide)"))
            if not all(n == 45 for n in complete.values()):
                print("   (from partial data: provisional)")
        else:
            print("Not enough data in every RQ yet.")
    text = buf.getvalue()
    print(text, end="")
    out = Path(a.out) if a.out else Path(a.results) / "reports" / f"analysis-{a.phase}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)


if __name__ == "__main__":
    main()
