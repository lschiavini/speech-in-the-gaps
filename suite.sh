#!/usr/bin/env bash
set -eu
source .venv/bin/activate
for n in "$@"; do
 python speech.py "$n" corpus
 python control.py "$n"
 python speech.py "$n" 30
done
