"""E-mail everything recorded so far, at a fixed interval while a campaign runs
(keeping the machine's reservation ahead of it, harness/reservation.py),
when it ends, and after a reboot that interrupted it.

usage (harness/campaign.sh starts it; the run.py arguments follow --):
  python3 harness/heartbeat.py --pid PID --log LOG [--every 10800] -- memarch [--repetitions 1]
  python3 harness/heartbeat.py --after-reboot      # from the crontab, at boot

Each message has the report of harness/report.py, the statistical analysis of
analysis/analyze.py (provisional while the phase runs), the state of the machine
(uptime, `lock status`, `lock tune status`), the end of the campaign log, and
attached: the per-experiment CSV and a .tar.gz of every record so far
(results/runs, results/phases, results/expected, results/reports, the campaign
log and the summaries of the validations), so that the analysis can start from
any message and nothing recorded is lost if the machine fails. A missing
message means that the machine or the campaign stopped: power cuts are
frequent where the evaluation runs.

results/campaign/running holds the campaign that is running (its PID, log and
arguments); campaign.sh removes it at the end. If it is still there at boot,
the campaign was interrupted by the reboot: --after-reboot says so by e-mail
(the reboot also ended the reservation and the preparation of the machine).
"""

import argparse
import datetime
import json
import os
import socket
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import configs  # noqa: E402
import notify  # noqa: E402
import reservation  # noqa: E402

RESULTS = common.REPO / "results"
STATE = RESULTS / "campaign" / "running"


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sh(*cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (p.stdout + p.stderr).strip()
    except Exception as exc:  # noqa: BLE001
        return f"({' '.join(cmd)} failed: {exc!r})"


def phase_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["memarch", "storage", "retrieval"])
    ap.add_argument("--mem-arch")
    ap.add_argument("--storage")
    ap.add_argument("--repetitions", type=int, default=10)
    a, _ = ap.parse_known_args(argv)
    return a


def bundle(log):
    """A .tar.gz of every record so far."""
    (RESULTS / "campaign").mkdir(parents=True, exist_ok=True)
    out = RESULTS / "campaign" / f"results-{socket.gethostname()}-{datetime.datetime.now():%Y%m%d-%H%M}.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        for name in ("runs", "phases", "expected", "reports"):
            if (RESULTS / name).exists():
                tar.add(RESULTS / name, arcname=f"results/{name}")
        if log and Path(log).exists():
            tar.add(log, arcname=f"campaign/{Path(log).name}")
        for summary in sorted((common.REPO / "validation").glob("*/summary.md")):
            tar.add(summary, arcname=f"validation/{summary.parent.name}/summary.md")
    for old in sorted((RESULTS / "campaign").glob("results-*.tar.gz"))[:-3]:  # keep the last three
        old.unlink()
    return out


def send(subject, argv, log, intro):
    a = phase_args(argv)
    cids = configs.phase_configs(a.phase, a.mem_arch, a.storage)
    tail = "\n".join(Path(log).read_text(errors="replace").splitlines()[-40:]) if log and Path(log).exists() else "(no log)"
    message = (f"{intro}\n\nHost {socket.gethostname()}, {now()}; uptime: {sh('uptime')}\n\n"
               f"lock status:\n{sh('lock', 'status')}\n\nlock tune status:\n{sh('lock', 'tune', 'status')}\n\n"
               f"Last lines of the campaign log ({log}):\n{tail}\n")  # fmt: skip
    attachments = []
    analysis = RESULTS / "reports" / f"analysis-{a.phase}.txt"
    cmd = [sys.executable, str(common.REPO / "analysis" / "analyze.py"), a.phase, "--out", str(analysis)]
    cmd += [x for k, v in (("--mem-arch", a.mem_arch), ("--storage", a.storage)) if v for x in (k, v)]
    try:  # the statistical analysis of what is recorded so far (provisional until the phase ends)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if proc.returncode == 0 and analysis.exists():
            attachments.append(analysis)
        else:
            message += f"\n(the statistical analysis failed: {proc.stderr[-1500:]})\n"
    except Exception as exc:  # noqa: BLE001
        message += f"\n(the statistical analysis failed: {exc!r})\n"
    try:
        attachments.insert(0, bundle(log))
    except Exception as exc:  # noqa: BLE001
        message += f"\n(the results bundle failed: {exc!r})\n"
    notify.send_report(RESULTS, a.phase, cids, a.repetitions, subject, message, attachments)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pid", type=int, help="the campaign's process")
    ap.add_argument("--log")
    ap.add_argument("--every", type=int, default=3 * 3600, help="seconds between messages (default 3 h)")
    ap.add_argument("--after-reboot", action="store_true")
    ap.add_argument("argv", nargs=argparse.REMAINDER, help="-- and the arguments of run.py")
    a = ap.parse_args()

    if a.after_reboot:
        if not STATE.exists():
            return
        state = json.loads(STATE.read_text())
        send("MACHINE REBOOTED: the campaign was interrupted", state["argv"], state["log"],
             f"The machine rebooted (power cut?) while the campaign started at {state['started']} was running. "
             "The reboot also ended the reservation and the preparation (lock). To resume: sudo lock start, "
             "sudo lock tune apply, then the same campaign command; the units already recorded are not run again.")  # fmt: skip
        return

    argv = a.argv[1:] if a.argv[:1] == ["--"] else a.argv
    started, sent, checked, alerted = time.monotonic(), 0, None, None
    # campaign.sh waits for this process: its end is the removal of STATE, not only the end of its PID
    while alive(a.pid) and STATE.exists():
        if checked is None or time.monotonic() - checked >= 3600:  # keep the reservation ahead
            checked = time.monotonic()
            try:
                changed, text = reservation.extend_if_needed()
                if changed:
                    print(f"{now()} heartbeat: {text}", flush=True)
            except Exception as exc:  # noqa: BLE001
                print(f"{now()} heartbeat: {exc}", flush=True)
                if alerted is None or time.monotonic() - alerted >= a.every:
                    alerted = time.monotonic()
                    send("WARNING: could not extend the reservation", argv, a.log,
                         f"{exc}\n\nThe phase stops when the reservation ends; extend it by hand (sudo lock extend --until ...).")
        time.sleep(30)
        if time.monotonic() - started >= (sent + 1) * a.every:
            sent += 1
            send(f"progress, {sent * a.every / 3600:g} h", argv, a.log, f"Progress message {sent} (every {a.every / 3600:g} h).")
    code = (RESULTS / "campaign" / "exit").read_text().strip() if (RESULTS / "campaign" / "exit").exists() else "?"
    send(f"campaign ended (exit {code})", argv, a.log,
         f"The campaign ended with exit status {code} (0: everything ran; see the log for a failure).")


if __name__ == "__main__":
    main()
