"""E-mail the processed results of a phase (harness/report.py).

The address is read from harness/notify.local, which git ignores, so that no
address goes into the repository:

    to = someone@example.org

Without that file nothing is sent. The message goes through the machine's
sendmail; a failure to send is logged and never stops the runs.
"""

import socket
import subprocess
import sys
from email.message import EmailMessage
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report  # noqa: E402

LOCAL = HERE / "notify.local"


def recipients():
    if not LOCAL.exists():
        return []
    out = []
    for line in LOCAL.read_text().splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "to" and value.strip():
            out.append(value.strip())
    return out


def send_report(results, phase, cids, repetitions, subject, message="", attachments=()):
    to = recipients()
    try:
        text, csv_path = report.build(Path(results), phase, cids, repetitions)
    except Exception as exc:  # noqa: BLE001 (a report must never stop the runs)
        text, csv_path = f"(the report failed: {exc!r})\n", None
    if not to:
        print(f"notify: no harness/notify.local, nothing sent ({subject})", flush=True)
        return
    msg = EmailMessage()
    msg["Subject"] = f"[memoization evaluation, {socket.gethostname()}] {subject}"
    msg["To"] = ", ".join(to)
    msg.set_content((message + "\n\n" if message else "") + text)
    if csv_path and Path(csv_path).exists():
        msg.add_attachment(Path(csv_path).read_bytes(), maintype="text", subtype="csv", filename=Path(csv_path).name)
    for path in attachments:
        path = Path(path)
        if path.exists():
            kind = ("application", "gzip") if path.suffix == ".gz" else ("text", "plain")
            msg.add_attachment(path.read_bytes(), maintype=kind[0], subtype=kind[1], filename=path.name)
    try:
        subprocess.run(["/usr/sbin/sendmail", "-t", "-oi"], input=msg.as_bytes(), check=True, timeout=60)
        print(f"notify: sent to {len(to)} recipient(s): {subject}", flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f"notify: could not send ({exc!r})", flush=True)
