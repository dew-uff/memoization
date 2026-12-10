"""Keep the machine's reservation (the laboratory's `lock`) ahead of a campaign.

usage: python3 harness/reservation.py [--margin-h 48] [--ahead-h 72]

When the reservation of the user running it ends in less than --margin-h
hours, extend it (`sudo lock extend`, which keeps the preparation and the
sessions) to --ahead-h hours from now, never past the 14 days lock allows: the
machine stays reserved for the campaign, but never long after it. heartbeat.py
calls extend_if_needed() every hour while a campaign runs; a failure is
e-mailed, since the phase stops when the reservation ends.
"""

import argparse
import datetime
import os
import pwd
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

STATE = Path("/etc/lock.state")
BRT = ZoneInfo("America/Sao_Paulo")  # lock reads and shows times in Brasília time
MAX_DAYS = 14


def reservation_end():
    """The end of the current user's reservation (aware datetime), or None."""
    try:
        owner, end, _ = STATE.read_text().strip().split("|", 2)
    except (OSError, ValueError):
        return None
    if owner != pwd.getpwuid(os.getuid()).pw_name:
        return None
    return datetime.datetime.fromtimestamp(int(end), BRT)


def extend_if_needed(margin_h=48, ahead_h=72):
    """(changed, message)."""
    end = reservation_end()
    now = datetime.datetime.now(BRT)
    if end is None:
        return False, "no reservation of this user: run `sudo lock start` and `sudo lock tune apply`"
    if end - now >= datetime.timedelta(hours=margin_h):
        return False, f"reservation until {end:%Y-%m-%d %H:%M} (Brasília): nothing to do"
    target = min(now + datetime.timedelta(hours=ahead_h), now + datetime.timedelta(days=MAX_DAYS, hours=-1))
    until = target.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M")
    proc = subprocess.run(["sudo", "-n", "lock", "extend", "--until", until], capture_output=True, text=True)
    text = (proc.stdout + proc.stderr).strip()
    if proc.returncode != 0:
        raise RuntimeError(f"`sudo lock extend --until {until}` failed (exit {proc.returncode}): {text}")
    return True, f"reservation extended from {end:%Y-%m-%d %H:%M} to {until} (Brasília): {text}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--margin-h", type=float, default=48)
    ap.add_argument("--ahead-h", type=float, default=72)
    a = ap.parse_args()
    try:
        print(extend_if_needed(a.margin_h, a.ahead_h)[1])
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
