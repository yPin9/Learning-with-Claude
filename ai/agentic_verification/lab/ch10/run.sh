#!/usr/bin/env bash
# Ch 10 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch10/run.sh            （需要網路：PyPI、OSV、deps.dev、npm registry）
#       RUN_DOWNLOADS=1 bash .../run.sh                          （另外查 pypistats.org，會被限速，選用）
#
# 安全規則：
#   - 本腳本**不安裝任何套件**。所有依賴清單只被讀取、查詢、掃描。
#   - 不對 lab/ch10/tabsplit 執行 uv lock / uv sync / uv run / pip-audit <專案路徑>：
#     它的 report extra 依賴一個不存在的套件（B11），解析它是禁止的。
#   - /tmp 裡的 lockcopy 只跑 `uv lock --check --offline` 和 `uv export --frozen`，
#     不跑 uv sync（UV_PROJECT_ENVIRONMENT 指向課程共用 venv，sync 會改到它）。
#
# OSV 資料庫、PyPI 版本、套件年齡每天都在變：漏洞數、天數和章節裡的數字不同是正常的，
# 章節引用的是 2026-12-09 的快照；package-lock.json 那一段（osv-scanner 與 npm audit）
# 是 2026-12-15 對 lockfile 跑過 `npm audit fix` 之後重跑的。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
SCRATCH=/tmp/av-scratch/ch10
PA=(pip-audit --cache-dir "$AV_TC/pip-audit-cache" --progress-spinner off)

# 印出指令、執行、把絕對路徑換成相對路徑，最後印 exit code
run() {
  echo "\$ $*" | sed -e "s#$AV_TC/#\$AV_TC/#g"
  "$@" 2>&1 | sed -e "s#$HERE/##g" -e "s#$AV_ROOT/##g" -e "s#$AV_TC/#\$AV_TC/#g"
  echo "[exit=${PIPESTATUS[0]}]"
}
section() { printf '\n######## %s\n' "$1"; }

bash "$AV_ROOT/lab/tools/home-diff.sh" mark

section "versions"
osv-scanner --version | head -1; pip-audit --version; echo "cyclonedx-py $(cyclonedx-py --version)"; uv --version; python --version
echo "node $(node --version), npm $(npm --version)"

section "1. 存在性檢查（check_deps.py）"
cd "$HERE"
run python -I check_deps.py agent_pr/requirements.txt
echo "--- 網路失敗時 fail closed（用一個連不上的 proxy 模擬）"
run env https_proxy=http://127.0.0.1:9 python -I check_deps.py agent_pr/requirements.txt

section "2. 不存在的套件在漏洞掃描器眼裡是什麼樣子"
echo "--- OSV API：查一個不存在的套件"
run curl -s -X POST https://api.osv.dev/v1/query -d '{"package":{"name":"fastapi-money-helper","ecosystem":"PyPI"},"version":"0.3.1"}'
echo
echo "--- pip-audit：預設 vs --strict"
run "${PA[@]}" -r agent_pr/only-missing.txt --no-deps --disable-pip
run "${PA[@]}" --strict -r agent_pr/only-missing.txt --no-deps --disable-pip
echo "--- osv-scanner：檔名不是 requirements.txt 時認不出格式；指定解析器後，不存在的套件直接不出現"
run osv-scanner scan source --no-resolve -L agent_pr/pinned.txt
run osv-scanner scan source --no-resolve -L requirements.txt:agent_pr/pinned.txt

section "3. lockfile：雜湊與漂移"
echo "--- uv.lock 裡的一個條目"
awk '/^name = "iniconfig"/{p=1} p{print} /^$/{if(p)exit}' "$AV_ROOT/lab/uv.lock"
run python -I lock_hash_check.py ../uv.lock iniconfig
run python -I lock_hash_check.py ../uv.lock iniconfig --tamper
echo "--- 漂移：在 /tmp 的副本刪掉一個依賴，不更新 lockfile"
rm -rf "$SCRATCH/lockcopy" && mkdir -p "$SCRATCH/lockcopy"
cp "$AV_ROOT/lab/pyproject.toml" "$AV_ROOT/lab/uv.lock" "$SCRATCH/lockcopy/"
cd "$SCRATCH/lockcopy"
run uv lock --check --offline
sed -i '' '/"syrupy",/d' pyproject.toml
run uv lock --check --offline
cmp -s uv.lock "$AV_ROOT/lab/uv.lock" && echo "(uv.lock 沒有被改寫)"
echo "--- PEP 751 pylock.toml：從原本的 lockfile 匯出（--frozen，不重新解析），交給 pip-audit --locked"
cp "$AV_ROOT/lab/pyproject.toml" .
run uv export -q --frozen --format pylock.toml -o pylock.toml
run "${PA[@]}" --locked .
cd "$HERE"

section "4. osv-scanner"
run osv-scanner scan source -L ../uv.lock
run osv-scanner scan source -L ../package-lock.json
echo "--- 同一份 lockfile 交給 npm audit（--package-lock-only：只讀 lockfile，不需要 node_modules，不安裝）"
(cd "$AV_ROOT/lab" && run npm audit --package-lock-only)
echo "--- 手寫的舊版依賴（只掃描，不安裝）"
cat vuln/requirements.txt
run osv-scanner scan source --no-resolve -L vuln/requirements.txt
run osv-scanner scan source -L vuln/requirements.txt
echo "--- 預設模式實際掃了哪些版本（--all-packages 的 JSON）"
osv-scanner scan source -L vuln/requirements.txt --format json --all-packages 2>/dev/null | python -I -c '
import json, sys
for r in json.load(sys.stdin)["results"]:
    for p in r["packages"]:
        name, ver = p["package"]["name"], p["package"]["version"]
        print(f"{name:<11}{ver:<11}{len(p.get("vulnerabilities", []))} records")'
echo "--- 改用 --data-source native（直接查 PyPI，不經 deps.dev）"
osv-scanner scan source --data-source native -L vuln/requirements.txt --format json --all-packages 2>/dev/null | python -I -c '
import json, sys
for r in json.load(sys.stdin)["results"]:
    for p in r["packages"]:
        name, ver = p["package"]["name"], p["package"]["version"]
        print(f"{name:<11}{ver:<11}{len(p.get("vulnerabilities", []))} records")'
echo "--- 有上界的範圍：jinja2>=2.10,<3"
run osv-scanner scan source --no-resolve -L vuln/ranged/requirements.txt
run osv-scanner scan source -L vuln/ranged/requirements.txt
echo "--- 同一天 PyPI 上的最新版"
for n in certifi jinja2; do
  curl -s "https://pypi.org/pypi/$n/json" | python -I -c "import json,sys; print('$n', json.load(sys.stdin)['info']['version'])"
done
echo "--- 一筆 OSV 紀錄長什麼樣子"
curl -s https://api.osv.dev/v1/vulns/PYSEC-2020-96 | python -I -c '
import json, sys
d = json.load(sys.stdin)
print(json.dumps({"id": d["id"], "aliases": d["aliases"],
                  "affected": [{"package": a["package"], "ranges": a["ranges"]} for a in d["affected"]]}, indent=1))'

section "5. pip-audit"
run "${PA[@]}" -r vuln/requirements.txt --no-deps --disable-pip
run "${PA[@]}" -r vuln/pinned.txt --no-deps --disable-pip
echo "--- PyPI 對 requests 2.19.0 回了幾筆漏洞紀錄（pip-audit 的資料來源）"
curl -s https://pypi.org/pypi/requests/2.19.0/json | python -I -c '
import json, sys
v = json.load(sys.stdin)["vulnerabilities"]
print(len(v), "records:", sorted(x["id"] for x in v))'
echo "--- 稽核課程 venv 本身（pip-audit 裝在哪個環境就稽核哪個環境；有快取時會快很多）"
t0=$SECONDS
run "${PA[@]}"
echo "(elapsed ~$((SECONDS - t0))s)"

section "6. SBOM（cyclonedx-py）"
mkdir -p sbom
run cyclonedx-py requirements --output-reproducible --sv 1.6 -o sbom/pinned.cdx.json vuln/pinned.txt
python -I -c '
import json
d = json.load(open("sbom/pinned.cdx.json"))
print(d["bomFormat"], d["specVersion"])
for c in d["components"]:
    print(" ", c["name"], c["version"], c["purl"])'
run osv-scanner scan source -L sbom/pinned.cdx.json
echo "--- 課程 venv 的 SBOM vs uv.lock"
cyclonedx-py environment --output-reproducible -o "$SCRATCH/labvenv.cdx.json" "$AV_TC/venv/bin/python"
python -I - "$SCRATCH/labvenv.cdx.json" "$AV_ROOT/lab/uv.lock" <<'EOF'
import json, sys, tomllib
from packaging.utils import canonicalize_name as c
sbom = {c(x["name"]) for x in json.load(open(sys.argv[1]))["components"]}
lock = tomllib.load(open(sys.argv[2], "rb"))["package"]
locked = {c(p["name"]) for p in lock if "registry" in p.get("source", {})}
print(f"uv.lock: {len(locked)} packages, venv SBOM: {len(sbom)} components")
for p in lock:
    for d in p.get("dependencies", []):
        if c(d["name"]) in locked - sbom:
            print(f"  only in lock: {d['name']:<15} (needed by {p['name']}, marker: {d.get('marker')})")
EOF

section "7. 在 tabsplit 副本上"
run python -I check_deps.py tabsplit/pyproject.toml
run osv-scanner scan source -r tabsplit
run osv-scanner scan source --allow-no-lockfiles -r tabsplit
echo "--- 用空 venv 產 tabsplit 的 SBOM（tabsplit 沒有被安裝，只讀 pyproject 當根元件）"
rm -rf "$SCRATCH/emptyvenv" && uv venv -q "$SCRATCH/emptyvenv"
run cyclonedx-py environment --output-reproducible --pyproject tabsplit/pyproject.toml -o sbom/tabsplit.cdx.json "$SCRATCH/emptyvenv/bin/python"
python -I -c '
import json
d = json.load(open("sbom/tabsplit.cdx.json"))
print("root:", d["metadata"]["component"]["name"], d["metadata"]["component"]["version"])
print("components:", len(d.get("components", [])))'
grep -c banker sbom/tabsplit.cdx.json

if [ "${RUN_DOWNLOADS:-0}" = 1 ]; then
  section "8.（選用）加上 pypistats 下載量"
  run python -I check_deps.py --downloads agent_pr/requirements.txt
fi

section "home-diff"
bash "$AV_ROOT/lab/tools/home-diff.sh" check
