#!/bin/bash
# Run from the development checkout with the fetched PR head as $1.
set -euo pipefail
umask 077
rev=$1
base=70a88f1c43db3e955b41f8ce6708a70716a78b5b
approved=fb0e37afa453096bf2ccda98ab5cd3739e7c4ad8
git merge-base --is-ancestor "$approved" "$rev"
git diff --exit-code "$approved" "$rev" -- clonker requirements.txt deployment engineering/probes/'*.py'
unit=clonker.service
systemctl is-active "$unit"
pid=$(systemctl show -p MainPID --value "$unit")
uname -srmo
/usr/bin/python3 -V
work=$(mktemp -d "$HOME/qual122.XXXXXXXX")
echo "Logs in $work"
trap 'echo "Stopped at line $LINENO. Report $work/report.txt"' ERR
exec > >(tee "$work/report.txt") 2>&1
echo "PR #131 $rev baseline $base service PID $pid"
for sha in "$base" "$rev"; do
    mkdir "$work/$sha"
    git archive "$sha" | tar -x -C "$work/$sha"
    (
        cd "$work/$sha"
        /usr/bin/python3 -m venv env
        py=$PWD/env/bin/python
        "$py" -m pip install -q --only-binary=:all: -r requirements.txt
        "$py" -m pip check
        "$py" -m pip freeze
    )
done
for round in 1 2 3; do
    for sha in "$base" "$rev"; do
        echo "Healthy cycle $round $sha"
        (cd "$work/$sha" && env/bin/python -B -m unittest engineering.probes.qualify_025.Qualification.test_cycles)
    done
done
cd "$work/$rev"
py=$PWD/env/bin/python
"$py" -B -m engineering.probes.http_121 3 > "$work/trials.jsonl"
"$py" -B - "$work/trials.jsonl" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    rows = [json.loads(line) for line in f]
unsent = [r for r in rows if r["delivery"] == "unsent"]
assert len(rows) == 216 and unsent and not any(r["wire"] for r in unsent)
print(len(rows), "trials,", len(unsent), "unsent with zero bytes")
PY
"$py" -B -m engineering.probes.http_119
"$py" -B -m unittest engineering.probes.qualify_025 engineering.probes.qualify_041 engineering.probes.qualify_038.Integration
systemctl is-active "$unit"
test "$(systemctl show -p MainPID --value "$unit")" = "$pid"
echo "Completed $rev, same PID $pid. Report $work/report.txt"
