#!/bin/bash
# A campaign of timing runs, unattended: optionally the validation first, then
# harness/run.py, with harness/heartbeat.py e-mailing everything recorded so far
# every 3 h, at the end, and (from the crontab, see REPRODUCING.md) after a
# reboot that interrupted it.
#
#   VALIDATE="--only exp1,exp2" harness/campaign.sh memarch --repetitions 1
#
# The arguments are those of harness/run.py. STOP_LOCK_AT_END, if set, releases
# the machine (sudo lock stop) when the campaign ends without a failure; after a
# failure the reservation is kept, to resume (heartbeat.py keeps it 2 to 3 days
# ahead while the campaign runs, then it ends by itself). VALIDATE, if set, runs
# harness/validate.py <phase> --input all --jobs 4 $VALIDATE first, and the
# campaign stops if any check fails. RESUME_AFTER_REBOOT, if set, makes the
# crontab's heartbeat.py --after-reboot reserve and prepare the machine and start
# the campaign again after a reboot (a power cut). Start it after `sudo lock start` and
# `sudo lock tune apply`, inside a tmux on the CPUs of the rest of the system,
# so that it survives the end of the SSH session:
#
#   taskset -c "$(lock tune cpus --rest)" tmux new -d -s campanha harness/campaign.sh memarch
#
# The log goes to results/campaign/<UTC time>.log.
set -u
cd "$(dirname "$0")/.."
mkdir -p results/campaign
STAMP=$(date -u +%Y-%m-%dT%H%M%SZ)
LOG="results/campaign/$STAMP.log"
exec > >(tee -a "$LOG") 2>&1

rm -f results/campaign/exit
# what heartbeat.py --after-reboot needs to report the campaign and, with RESUME_AFTER_REBOOT, to start it again
write_state() {  # $1: the validation still to do
  STATE_VALIDATE="$1" python3 -c 'import json, os, sys; e = os.environ.get; print(json.dumps({
    "pid": int(sys.argv[1]), "log": sys.argv[2], "started": sys.argv[3], "argv": sys.argv[4:],
    "resume": bool(e("RESUME_AFTER_REBOOT")), "env": {k: v for k, v in (("VALIDATE", e("STATE_VALIDATE")),
    ("STOP_LOCK_AT_END", e("STOP_LOCK_AT_END")), ("EVERY", e("EVERY")), ("RESUME_AFTER_REBOOT", e("RESUME_AFTER_REBOOT"))) if v}}))' \
    $$ "$LOG" "$STAMP" "${@:2}" > results/campaign/running.part &&
    sync results/campaign/running.part && mv results/campaign/running.part results/campaign/running
}
write_state "${VALIDATE-}" "$@"
python3 harness/heartbeat.py --pid $$ --log "$LOG" --every "${EVERY:-10800}" -- "$@" &

echo "$(date -Is) campaign: run.py $*; VALIDATE=${VALIDATE-unset}; affinity $(taskset -cp $$ | sed 's/.*: //')"
status=0
if [ -n "${VALIDATE-}" ]; then
  echo "$(date -Is) validation: harness/validate.py $1 --input all --jobs 4 $VALIDATE"
  # shellcheck disable=SC2086
  python3 harness/validate.py "$1" --input all --jobs 4 $VALIDATE || status=$?
  echo "$(date -Is) validation exit $status"
  [ "$status" -ne 0 ] || write_state "" "$@"  # a restart does not validate again
fi
if [ "$status" -eq 0 ]; then
  python3 harness/run.py "$@" || status=$?
  echo "$(date -Is) run.py exit $status"
fi
echo "$status" > results/campaign/exit
if [ "$status" -eq 0 ] && [ -n "${STOP_LOCK_AT_END-}" ]; then
  echo "$(date -Is) releasing the machine: sudo lock stop"
  sudo -n lock stop || echo "$(date -Is) sudo lock stop failed"
fi
# tells heartbeat.py that the campaign ended: it sends the last e-mail and exits
rm -f results/campaign/running
wait
