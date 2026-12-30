"""E-mail everything recorded so far, at a fixed interval while a campaign runs
(keeping the machine's reservation ahead of it, harness/reservation.py),
when it ends, and after a reboot that interrupted it.

usage (harness/campaign.sh starts it; the run.py arguments follow --):
  python3 harness/heartbeat.py --pid PID --log LOG [--every 10800] -- memarch [--repetitions 1]
  python3 harness/heartbeat.py --after-reboot      # from the crontab, at boot

Each message has the report of harness/report.py, the statistical analysis of
analysis/analyze.py (provisional while the phase runs), the state of the machine
(uptime, `lock status`, `lock tune status`), the end of the campaign log, and
attached: the per-experiment CSV and a .tar.gz of the raw data that is not in
the repository's HEAD yet (results/runs, results/phases, validation), so that,
with the commits pushed, nothing recorded is lost if the machine fails. Commit
and push now and then: it keeps that attachment small. The .tar.gz of every
record so far stays in results/campaign (the last three): Gmail refused the
messages that carried it. sendmail accepts a message before the recipient's
server does, so each message first looks for the previous one among the bounces
in the local mailbox; if it came back, this one says so and goes without the
.tar.gz. A missing message means that the machine or the campaign stopped, or
that the message was refused: power cuts are frequent where the evaluation runs.

results/campaign/running holds the campaign that is running (its PID, log and
arguments); campaign.sh removes it at the end. If it is still there at boot,
the campaign was interrupted by the reboot: --after-reboot says so by e-mail
(the reboot also ended the reservation and the preparation of the machine). If
the campaign was started with RESUME_AFTER_REBOOT, it then reserves the machine
for 3 days, prepares it and starts the same campaign in a tmux; while `lock`
refuses (someone else reserved the machine or is using it), it tries again every
10 minutes for 2 days. The units already recorded are not run again.
"""

import argparse
import datetime
import email.utils
import json
import mailbox
import os
import shlex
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
LAST_MAIL = RESULTS / "campaign" / "last-mail"  # when the last message was sent (ISO 8601)
RAW_DATA = ("results/runs", "results/phases", "validation")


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


def uncommitted():
    """The raw-data files that are not in HEAD, or differ from it (relative to the repository)."""
    def git(*args):
        out = subprocess.run(["git", "-C", str(common.REPO), *args, "--", *RAW_DATA], check=True, capture_output=True,
                             timeout=120, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}).stdout  # fmt: skip
        return {os.fsdecode(f) for f in out.split(b"\0") if f}

    files = git("diff", "--name-only", "--no-renames", "--diff-filter=d", "-z", "HEAD")
    files |= git("ls-files", "--others", "--exclude-standard", "-z")
    return sorted(f for f in files if not f.endswith(".part"))  # .part: a record still being written


def bundle_uncommitted(files):
    """A .tar.gz of these files, for the e-mail."""
    out = RESULTS / "campaign" / f"uncommitted-{socket.gethostname()}-{datetime.datetime.now():%Y%m%d-%H%M}.tar.gz"
    with tarfile.open(out, "w:gz") as tar:
        for name in files:
            tar.add(common.REPO / name, arcname=name)
    for old in sorted((RESULTS / "campaign").glob("uncommitted-*.tar.gz"))[:-3]:  # keep the last three
        old.unlink()
    return out


def bounced():
    """The error of the evaluation's messages returned since the last one was sent, or None."""
    if not LAST_MAIL.exists():
        return None
    since = datetime.datetime.fromisoformat(LAST_MAIL.read_text().strip())
    box = Path("/var/mail") / Path.home().owner()
    if not box.exists():
        return None
    for m in reversed(list(mailbox.mbox(box, create=False))):
        if not m["X-Failed-Recipients"] or email.utils.parsedate_to_datetime(m["Date"]) < since:
            continue
        text = m.as_bytes().decode(errors="replace")
        if f"[memoization evaluation, {socket.gethostname()}]" in " ".join(text.split()):
            error = [l.strip() for l in text.splitlines() if l.strip()[:1] == "5" and l.strip()[:3].isdigit()]
            return f"{m['Date']}: " + (" ".join(error) or "no SMTP error in the bounce")
    return None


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
        message += f"\nEvery record so far, on the machine only (not attached): {bundle(log)}\n"
    except Exception as exc:  # noqa: BLE001
        message += f"\n(the results bundle failed: {exc!r})\n"
    try:
        error = bounced()
    except Exception as exc:  # noqa: BLE001
        error = None
        message += f"\n(could not look for bounces: {exc!r})\n"
    try:
        files = uncommitted()
        message += f"\nRaw-data files not committed yet: {len(files)}.\n"
        if files:
            path = bundle_uncommitted(files)
            if error is None:
                attachments.insert(0, path)
                message += f"They are attached ({path.name}); commit and push them to keep the attachment small.\n"
            else:
                message += f"They are NOT attached (the previous message was returned), only on the machine: {path}\n"
    except Exception as exc:  # noqa: BLE001
        message += f"\n(the bundle of the uncommitted files failed: {exc!r})\n"
    if error is not None:
        message = f"WARNING: a previous message was returned by the mail server. {error}\n\n{message}"
    LAST_MAIL.write_text(now() + "\n")
    notify.send_report(RESULTS, a.phase, cids, a.repetitions, subject, message, attachments)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def campaign_running(state):
    """Whether the campaign of the state file is running (its PID may be another process's after a reboot)."""
    try:
        return b"campaign.sh" in Path(f"/proc/{state['pid']}/cmdline").read_bytes()
    except OSError:
        return False


def prepare_machine():
    """Reserve (3 days, extended as the campaign runs) and prepare the machine: the error, or None."""
    if reservation.reservation_end() is None:
        until = (datetime.datetime.now(reservation.BRT) + datetime.timedelta(hours=72)).strftime("%Y-%m-%d %H:00")
        p = subprocess.run(["sudo", "-n", "lock", "start", "--until", until], capture_output=True, text=True)
        if p.returncode != 0:
            return f"`sudo lock start --until {until}` failed: {(p.stdout + p.stderr).strip()}"
    p = subprocess.run(["sudo", "-n", "lock", "tune", "apply"], capture_output=True, text=True)
    if p.returncode != 0:
        return f"`sudo lock tune apply` failed: {(p.stdout + p.stderr).strip()}"
    return None


def after_reboot(retry_s=600, tries=288):
    """Report the campaign a reboot interrupted and, if it asked for it, start it again."""
    # cron gives neither lock's folder nor the user's systemd, which harness/common.py asks for Docker's processes
    os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    os.environ.setdefault("LANG", "C.UTF-8")
    if not STATE.exists():
        return
    text = STATE.read_text()
    state = json.loads(text)
    if campaign_running(state):
        return
    argv, log = state["argv"], state["log"]
    for _ in range(30):  # Docker may still be starting
        if subprocess.run(["docker", "info"], capture_output=True).returncode == 0:
            break
        time.sleep(10)
    resume = state.get("resume")
    send("MACHINE REBOOTED: the campaign was interrupted", argv, log,
         f"The machine rebooted (power cut?) while the campaign started at {state['started']} was running. "
         "The reboot also ended the reservation and the preparation (lock). "
         + ("The campaign will now be started again automatically; another message will confirm it. " if resume else
            "To resume: sudo lock start, sudo lock tune apply, then the same campaign command; ")
         + "The units already recorded are not run again.")  # fmt: skip
    if not resume:
        return
    for attempt in range(tries):
        if not STATE.exists() or STATE.read_text() != text:
            print(f"{now()} after-reboot: the campaign was started or ended by hand; nothing to do", flush=True)
            return
        error = prepare_machine()
        if error is None:
            break
        print(f"{now()} after-reboot: {error}", flush=True)
        if attempt == 0:
            send("campaign NOT restarted yet", argv, log,
                 f"{error}\n\nTrying again every {retry_s // 60} minutes, for {tries * retry_s // 3600} hours.")
        time.sleep(retry_s)
    else:
        send("campaign NOT restarted: start it by hand", argv, log, f"The last error: {error}")
        return
    rest = subprocess.run(["lock", "tune", "cpus", "--rest"], capture_output=True, text=True).stdout.strip()
    command = shlex.join(["env", *(f"{k}={v}" for k, v in state["env"].items()), "harness/campaign.sh", *argv])
    p = subprocess.run(["taskset", "-c", rest, "tmux", "new", "-d", "-s", "campanha", "-c", str(common.REPO), command],
                       capture_output=True, text=True)  # fmt: skip
    time.sleep(5)
    started = p.returncode == 0 and STATE.exists() and STATE.read_text() != text
    print(f"{now()} after-reboot: {'restarted' if started else 'NOT restarted'}: {command} {p.stderr}", flush=True)
    if started:
        send("campaign restarted after the reboot", argv, json.loads(STATE.read_text())["log"], f"Command: {command}")
    else:
        send("campaign NOT restarted: start it by hand", argv, log, f"Command: {command}\n{p.stdout}{p.stderr}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pid", type=int, help="the campaign's process")
    ap.add_argument("--log")
    ap.add_argument("--every", type=int, default=3 * 3600, help="seconds between messages (default 3 h)")
    ap.add_argument("--after-reboot", action="store_true")
    ap.add_argument("argv", nargs=argparse.REMAINDER, help="-- and the arguments of run.py")
    a = ap.parse_args()

    if a.after_reboot:
        after_reboot()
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
