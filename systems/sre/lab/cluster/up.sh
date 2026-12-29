#!/usr/bin/env bash
# 建一個 1 個控制平面＋N 個工作節點的 kind 叢集，並放進小服務映像檔。
# 用法：bash cluster/up.sh sre-chNN [工作節點數，預設 2]。缺工具時以 77 結束。
# KIND_IMAGE 可以指定節點版本（升級章用）；不指定就用你那版 kind 的預設值。
set -euo pipefail
cd "$(dirname "$0")/.."
bash tools/need-cluster.sh
name=${1:?要給叢集名稱，例如 sre-ch36}; workers=${2:-2}
case $name in sre-*) ;; *) echo "名稱要用 sre- 開頭，清理時才不會刪到別的叢集" >&2; exit 2;; esac
if [ -n "$(kind get clusters 2>/dev/null)" ]; then
  echo "已經有叢集在跑：$(kind get clusters 2>/dev/null | tr '\n' ' ')。先確認是不是你的，刪掉再來。" >&2; exit 2
fi
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
{ echo "kind: Cluster"; echo "apiVersion: kind.x-k8s.io/v1alpha4"; echo "nodes:"; echo "- role: control-plane"
  for _ in $(seq "$workers"); do echo "- role: worker"; done; } > "$tmp/kind.yaml"
kind create cluster --name "$name" --config "$tmp/kind.yaml" ${KIND_IMAGE:+--image "$KIND_IMAGE"} --quiet
export KUBECONFIG="$tmp/kc"; kind get kubeconfig --name "$name" > "$KUBECONFIG"
kubectl wait node --all --for=condition=Ready --timeout=90s >/dev/null
docker build -q -f cluster/Dockerfile -t kaiyan/svc:v1 . >/dev/null 2>"$tmp/build.log" || { cat "$tmp/build.log" >&2; exit 1; }
docker save kaiyan/svc:v1 -o "$tmp/svc.tar"
kind load image-archive "$tmp/svc.tar" --name "$name" >/dev/null
echo "叢集 $name 就緒：$(kubectl get nodes --no-headers | wc -l | tr -d ' ') 個節點，$(kubectl get nodes -o jsonpath='{.items[0].status.nodeInfo.kubeletVersion}')"
