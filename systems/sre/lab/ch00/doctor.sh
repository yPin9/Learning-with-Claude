#!/usr/bin/env bash
# 列出 lab 需要的工具。必要的缺了 exit 1；選配的缺了只會說明影響哪幾章。
cd "$(dirname "$0")/.."
miss=0
have() { command -v "$1" >/dev/null 2>&1; }
echo "[必要]"
if have uv; then echo "  uv          $(uv --version | cut -d' ' -f2)"; else echo "  uv          缺少，見 Ch 0「安裝」"; miss=1; fi
if have uv && py=$(uv run --quiet python -V 2>/dev/null); then echo "  Python      ${py#Python }"; else echo "  Python      uv 還沒準備好 3.13"; miss=1; fi
echo "[選配]"
if bash tools/need-cluster.sh >/dev/null 2>&1; then echo "  叢集        可用"; else echo "  叢集        沒有（影響 Ch 36–41、練習 F）"; fi
if bash tools/need-prom.sh >/dev/null 2>&1; then echo "  promtool    可用"; else echo "  promtool    沒有（影響 Ch 8、12、練習 B 各一小段）"; fi
if have prometheus; then echo "  prometheus  可用"; else echo "  prometheus  沒有（影響 Ch 9 最後一個實驗）"; fi
if have docker && docker info >/dev/null 2>&1; then echo "  Docker      可用"; else echo "  Docker      沒有（影響 Ch 31、33、35 各一段）"; fi
if have openssl; then echo "  openssl     可用"; else echo "  openssl     沒有（影響 Ch 32 一段）"; fi
exit $miss
