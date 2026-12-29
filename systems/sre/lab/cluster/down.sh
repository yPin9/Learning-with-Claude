#!/usr/bin/env bash
# 刪掉自己建的叢集：bash cluster/down.sh sre-chNN
set -euo pipefail
name=${1:?要給叢集名稱}
case $name in sre-*) ;; *) echo "只刪 sre- 開頭的叢集" >&2; exit 2;; esac
kind delete cluster --name "$name" --quiet && echo "已刪除 $name"
