#!/usr/bin/env bash
# 檢查你的部署檔：bash practice-f/check.sh practice-f/mine/app.yaml
# 沒有叢集就先建一座，跑完留著，改完可以直接再跑；做完用 bash cluster/down.sh sre-practice-f 刪掉。
set -euo pipefail
here=$PWD; cd "$(dirname "$0")/.."
files=(); for f in "$@"; do [ -e "$f" ] && files+=("$f") || files+=("$here/$f"); done
[ ${#files[@]} -gt 0 ] || { echo "用法：bash practice-f/check.sh 你的檔案.yaml" >&2; exit 2; }
for f in "${files[@]}"; do [ -s "$f" ] || { echo "找不到檔案，或檔案是空的：$f" >&2; exit 2; }; done
bash tools/need-cluster.sh >&2 || exit $?
kind get clusters 2>/dev/null | grep -qx sre-practice-f || bash cluster/up.sh sre-practice-f
exec uv run --quiet python practice-f/check.py "${files[@]}"
