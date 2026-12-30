#!/usr/bin/env bash
set -euo pipefail
source .venv/bin/activate
mkdir -p work/lang results
git -C work/tinyasr sparse-checkout set --no-cone "/src/" "/include/" "/Cargo.toml" "/models/"
clang -I work/tinyasr/include inventory.c work/tinyasr/target/release/libtinyasr.a -o work/inventory
export LC_ALL=C
for path in work/tinyasr/models/*.tzf.gz; do
 name=$(basename "$path" .gz)
 gzip -dc "$path" >"work/lang/$name"
 echo "$name $(work/inventory "work/lang/$name" | paste -sd, -)"
done >work/inventory.txt
diff <(sort evidence/inventory.txt) <(sort work/inventory.txt)
python languages_data.py
python languages.py verify
