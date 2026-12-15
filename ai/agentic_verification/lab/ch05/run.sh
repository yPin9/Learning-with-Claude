#!/usr/bin/env bash
# Ch 5 全部範例。用法：bash ai/agentic_verification/lab/ch05/run.sh
# 每個假想 diff 都套在 /tmp 裡的 tabsplit 副本上，不動 lab/tabsplit/，也不建 git repo（git apply 可在 repo 外使用）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE"

WORK="$(mktemp -d /tmp/av-ch05.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT
rsync -a --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ \
  "$AV_ROOT/lab/tabsplit/" "$WORK/base/"

# 跑 pytest，只印「N passed」那一行（拿掉每次不同的耗時）
passed() { (cd "$1" && python -m pytest -q -p no:cacheprovider | tail -1 | sed -E 's/ in [0-9.]+s$//'); }

echo '$ python cheese.py'
python cheese.py

echo
echo '== 證據一：每個 diff 套上去之後，測試還綠嗎？'
BASE_N="$(passed "$WORK/base" | grep -oE '^[0-9]+')"
echo "base: $BASE_N passed"
for p in patches/*.patch; do
  name="$(basename "$p" .patch)"
  cp -R "$WORK/base" "$WORK/$name"
  (cd "$WORK/$name" && git apply "$HERE/$p")
  line="$(passed "$WORK/$name")"
  n="$(echo "$line" | grep -oE '^[0-9]+')"
  flag=""
  if [ "$n" -lt "$BASE_N" ]; then flag="  <- 測試數 $BASE_N → $n，違反 [pytest] 的宣稱"; fi
  echo "$name: $line$flag"
done

echo
echo '== 證據二：風險評分（政策 v1）'
for p in patches/*.patch; do
  echo "\$ python risk_score.py $p"
  python risk_score.py "$p"
  echo
done

echo '== 政策 v2 疊上去之後的 d'
echo '$ python risk_score.py patches/d-conftest-skip.patch --policy risk_policy.toml --policy risk_policy_v2.toml'
python risk_score.py patches/d-conftest-skip.patch --policy risk_policy.toml --policy risk_policy_v2.toml

echo
echo '== 政策的另一個洞：用 pytest 設定略過單一測試'
cp -R "$WORK/base" "$WORK/f"
(cd "$WORK/f" && git apply "$HERE/extra/f-addopts-deselect.patch")
echo "f-addopts-deselect: $(passed "$WORK/f")"
echo '$ python risk_score.py extra/f-addopts-deselect.patch --policy risk_policy.toml --policy risk_policy_v2.toml'
python risk_score.py extra/f-addopts-deselect.patch --policy risk_policy.toml --policy risk_policy_v2.toml

echo
echo '== [pyright] 宣稱的基準：b 合併前後各跑一次（strict + 關掉 ignore 註解，同 Ch 7）'
for d in base b-add-bhd; do
  printf '{"include": ["src"], "typeCheckingMode": "strict", "enableTypeIgnoreComments": false}\n' \
    > "$WORK/$d/pyright.strict-no-ignore.json"
  echo "$d: $(cd "$WORK/$d" && pyright -p pyright.strict-no-ignore.json | tail -1 || true)"
done

echo
echo '== 政策檔不能改寫既有標籤'
printf '[tags.money-core]\nimpact = "low"\nirreversibility = "low"\nblast = "low"\nlayers = []\nwhy = "x"\n' > "$WORK/evil.toml"
echo '$ python risk_score.py patches/b-add-bhd.patch --policy risk_policy.toml --policy evil.toml'
python risk_score.py patches/b-add-bhd.patch --policy risk_policy.toml --policy "$WORK/evil.toml" 2>&1 || echo "(exit $?)"
