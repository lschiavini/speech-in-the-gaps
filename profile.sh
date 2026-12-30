#!/usr/bin/env bash
set -eu
source .venv/bin/activate
export HF_HUB_OFFLINE=1
for n in tiny parakeet moonshine small distil turbo large; do
 python timing.py "$n"
done
