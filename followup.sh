set -eu
source .venv/bin/activate
export HF_HUB_OFFLINE=1
for n in 17 18; do python replay.py "$n"; done
for n in greedy stream gate context2 context5 context10; do python intervention.py "$n"; done
