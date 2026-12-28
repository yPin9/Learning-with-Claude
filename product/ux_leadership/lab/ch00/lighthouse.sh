#!/usr/bin/env bash
# 用 Playwright 的 Chromium 跑一次 Lighthouse，報告寫在暫存目錄。
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d)
node app/server.mjs --port "${UXLAB_PORT:-8742}" > "$T/server.log" 2>&1 & PID=$!
trap 'kill $PID 2>/dev/null || true; wait $PID 2>/dev/null || true; rm -rf "$T"' EXIT
sleep 1
kill -0 $PID 2>/dev/null || { grep -m1 Error "$T/server.log"; exit 1; }
export CHROME_PATH=$(node -e 'import("playwright").then(p=>console.log(p.chromium.executablePath()))')
npx lighthouse "http://127.0.0.1:${UXLAB_PORT:-8742}/${1:-rooms.html}" --quiet --chrome-flags="--headless=new" --output=json --output-path="$T/r.json"
node -e '
const r = JSON.parse(require("fs").readFileSync(process.argv[1]));
for (const k of ["performance", "accessibility"]) console.log(k.padEnd(26), Math.round(r.categories[k].score * 100));
for (const k of ["largest-contentful-paint", "cumulative-layout-shift", "total-blocking-time"]) console.log(k.padEnd(26), r.audits[k].displayValue);
' "$T/r.json"
