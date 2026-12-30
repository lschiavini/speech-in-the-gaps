set -eu
source .venv/bin/activate
export HF_HUB_OFFLINE=1
for n in "$@"; do python languages.py "$n";done
