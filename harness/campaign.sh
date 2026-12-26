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
# campaign stops if any check fails. Start it after `sudo lock start` and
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
python3 -c 'import json, sys; print(json.dumps({"pid": int(sys.argv[1]), "log": sys.argv[2], "started": sys.argv[3], "argv": sys.argv[4:]}))' \
  $$ "$LOG" "$STAMP" "$@" > results/campaign/running
python3 harness/heartbeat.py --pid $$ --log "$LOG" --every "${EVERY:-10800}" -- "$@" &

echo "$(date -Is) campaign: run.py $*; VALIDATE=${VALIDATE-unset}; affinity $(taskset -cp $$ | sed 's/.*: //')"
status=0
if [ -n "${VALIDATE-}" ]; then
  echo "$(date -Is) validation: harness/validate.py $1 --input all --jobs 4 $VALIDATE"
  # shellcheck disable=SC2086
  python3 harness/validate.py "$1" --input all --jobs 4 $VALIDATE || status=$?
  echo "$(date -Is) validation exit $status"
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
