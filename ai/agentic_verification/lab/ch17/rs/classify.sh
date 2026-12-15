#!/usr/bin/env bash
# 用法：bash classify.sh <mutants.out 目錄>：對 missed.txt 裡每個 mutant 套上它的 diff，跑 compare.rs。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"   # 不 source 的話 cargo 會用到家目錄的 ~/.cargo
OUT="$1"
W=/tmp/av-scratch/ch17/rs-classify
rm -rf "$W"; mkdir -p "$W/examples"
cp -R "$HERE/Cargo.toml" "$HERE/src" "$W/"
cp "$HERE/src/lib.rs" "$W/examples/orig.rs"
cp "$HERE/classify/compare.rs" "$W/examples/compare.rs"
python -c 'import json,sys
for o in json.load(open(sys.argv[1]))["outcomes"]:
    if o["summary"] == "MissedMutant": print(o["diff_path"] + "\t" + o["scenario"]["Mutant"]["name"])' "$OUT/outcomes.json" |
while IFS=$'\t' read -r diff name; do
  cp "$HERE/src/lib.rs" "$W/src/lib.rs"
  patch -s "$W/src/lib.rs" < "$OUT/$diff"
  printf '%-55s ' "$name"
  (cd "$W" && cargo run -q --example compare 2>/dev/null)
done
