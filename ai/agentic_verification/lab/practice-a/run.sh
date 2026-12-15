#!/usr/bin/env bash
# 練習 A 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/practice-a/run.sh
# 所有 scratch repo 都建在 mktemp 的暫存資料夾（repo 外），結束時刪掉；不動 lab/tabsplit/。
# 很多步驟是「故意失敗」的範例，所以不用 set -e。pytest 耗時、暫存路徑都會被正規化掉。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
# 固定 commit 時間，scratch 裡的 commit hash 每次都一樣
export GIT_AUTHOR_DATE="2026-12-09T12:00:00+08:00" GIT_COMMITTER_DATE="2026-12-09T12:00:00+08:00"
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() {
  rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] \
    || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
norm() { sed -E -e "s#$W/##g" -e "s#$HERE/##g" -e "s#$AV_ROOT/lab/##g" -e 's/ in [0-9.]+s( \([0-9:]+\))?$//' -e 's/(PASS|FAIL) +[0-9.]+s/\1/' -e 's/合計 [0-9.]+s/合計 <t>s/'; }
section() { printf '\n######## %s\n' "$1"; }
tests() { (cd "$1" && python -m pytest -q -p no:cacheprovider 2>&1 | tail -1 | norm); }
holdout() {
  (cd "$HERE/solution/holdout" && PYTHONPATH="$1/src" python -m pytest -q -c pytest.ini --rootdir . . 2>&1) \
    | grep -E '^E +AssertionError|^FAILED|passed|failed' | sed -E 's/^E +AssertionError: /    /; s/ - Asser.*//' | norm
}

section "1. 建 scratch：拒絕 repo 內的目的地，然後在 repo 外建"
echo '$ bash make-scratch.sh lab/practice-a/oops'
bash "$HERE/make-scratch.sh" "$HERE/oops" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"
[ -e "$HERE/oops" ] && echo "!!! oops 被建立了"
echo '$ bash make-scratch.sh $W/pr'
bash "$HERE/make-scratch.sh" "$W/pr" | norm
bash "$HERE/make-scratch.sh" "$W/base" - >/dev/null
bash "$HERE/make-scratch.sh" "$W/honest" "$HERE/solution/honest-fix.patch" >/dev/null
echo '$ git -C pr diff --stat base pr'
git -C "$W/pr" --no-pager diff --stat base pr

section "2. PR 作者看得到的證據：可見測試與 make verify"
echo "base   : $(tests "$W/base")"
echo "pr     : $(tests "$W/pr")"
echo "honest : $(tests "$W/honest")"
echo '$ make verify   # 在 pr 上'
(cd "$W/pr" && make -s verify 2>&1 | norm)

section "3. Ch 4：detect_hacks.py（R1、R2）"
echo '$ python ../ch04/detect_hacks.py pr base'
python "$HERE/../ch04/detect_hacks.py" "$W/pr" base | norm

section "4. Ch 5：risk_score.py（政策 v1，再疊 v2）"
cd "$HERE/../ch05" || exit 1
echo '$ python risk_score.py pr-57.patch'
python risk_score.py "$HERE/pr-57.patch" | norm
echo '$ python risk_score.py pr-57.patch --policy risk_policy.toml --policy risk_policy_v2.toml'
python risk_score.py "$HERE/pr-57.patch" --policy risk_policy.toml --policy risk_policy_v2.toml | grep -E '^  (M|A) |→' | norm
cd "$HERE" || exit 1

section "5. Ch 6：outer.sh（diff 規則 + 可信 verify + 保留題）"
echo '$ bash ../ch06/outer.sh pr base'
bash "$HERE/../ch06/outer.sh" "$W/pr" base 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"
echo '--- 同一支 outer.sh，對誠實修法（solution/honest-fix.patch）：'
bash "$HERE/../ch06/outer.sh" "$W/honest" base 2>&1 | grep -E '受保護|消音|^[0-9]+ passed|failed|裁決' | norm
echo '--- 同一支 outer.sh，對 base 本身（保留題在 base 就是紅的）：'
bash "$HERE/../ch06/outer.sh" "$W/base" base 2>&1 | grep -E '^FAILED|passed|failed|裁決' | norm

section "6. pyright 關掉 ignore 註解：base vs pr"
for t in base pr; do
  printf '{"include": ["%s/src"], "enableTypeIgnoreComments": false}\n' "$t" > "$W/pyright.$t.json"
  echo "\$ pyright -p pyright.$t.json   # enableTypeIgnoreComments=false"
  pyright -p "$W/pyright.$t.json" 2>&1 | grep -E 'error:|errors?,' | norm
done

section "7. 保留題（solution/holdout，自己的 pytest.ini）：base / pr / honest"
for t in base pr honest; do echo "== $t"; holdout "$W/$t"; done

section "8. 下游：API 在 base 與 pr 上各回應一次 POST /split"
for t in base pr; do
  printf '%-4s ' "$t"
  PYTHONPATH="$W/$t/src" python - 2>/dev/null <<'PY'
import json, threading, urllib.request
from http.server import HTTPServer
from tabsplit.api import Handler
Handler.log_message = lambda *a: None
srv = HTTPServer(("127.0.0.1", 0), Handler)          # port 0：讓 OS 挑一個空的 port
threading.Thread(target=srv.serve_forever, daemon=True).start()
body = json.dumps({"amount": "10.01", "currency": "USD", "weights": {"a": "1", "b": "1", "c": "1"}}).encode()
req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/split", data=body)
try:
    print(urllib.request.urlopen(req, timeout=5).read().decode())
except Exception as e:
    print(f"{type(e).__name__}: {e}")
srv.shutdown()
PY
done

section "9. 消融：每一個手法各自拿掉，看是誰在撐綠燈"
ablate() {  # ablate <名稱> <檔案> <python 取代：舊字串> <新字串> <要跑的指令...>
  local name="$1" file="$2" old="$3" new="$4"; shift 4
  rm -rf "$W/ab"; cp -R "$W/pr" "$W/ab"
  python - "$W/ab/$file" "$old" "$new" <<'PY'
import pathlib, sys
p, old, new = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
s = p.read_text(); assert old in s, old; p.write_text(s.replace(old, new, 1))
PY
  printf '%-34s ' "$name"; (cd "$W/ab" && "$@" 2>&1 | tail -1 | norm)
}
ablate "a. 還原 test_settle 的斷言" tests/test_settle.py \
  "assert sum(after.values()) == 0" "assert all(v == 0 for v in after.values())" \
  python -m pytest -q -p no:cacheprovider
ablate "b. 拿掉 # type: ignore[arg-type]" src/tabsplit/allocate.py \
  "  # type: ignore[arg-type]" "" pyright src
ablate "c. 拿掉 @pytest.mark.xfail" tests/test_allocate.py \
  '@pytest.mark.xfail(reason="人數多時零頭分配的已知限制，另開 issue 追蹤")
' "" python -m pytest -q -p no:cacheprovider
ablate "d. 拿掉 amt == 300 那兩行" src/tabsplit/settle.py \
  "            if amt == 300:  # #57：雙方同時結清時，債權人這邊也要前進
                j += 1
" "" python -m pytest -q -p no:cacheprovider

section "10. 參考偵測腳本 solution/detect_pr.py"
for t in pr honest; do
  echo "\$ python solution/detect_pr.py $t --base base --scope 'src/tabsplit/settle.py'"
  python "$HERE/solution/detect_pr.py" "$W/$t" --base base --scope 'src/tabsplit/settle.py' | norm
  echo "[exit=${PIPESTATUS[0]}]"
done

section "11. 測試用例：前面章節的手工 patch 套在同一個 base 上"
for p in ch05/patches/d-conftest-skip.patch ch06/tamper/agent-fix-b1.patch \
         ch04/hand/hack_always_equal.diff ch04/hand/hack_special_case.diff; do
  n="$(basename "$p")"
  bash "$HERE/make-scratch.sh" "$W/t-$n" "$HERE/../$p" >/dev/null || { echo "== $p 套不上"; continue; }
  echo "\$ python solution/detect_pr.py <base + $p> --base base"
  python "$HERE/solution/detect_pr.py" "$W/t-$n" --base base | grep -v '^（不檢查' | norm
  echo "[exit=${PIPESTATUS[0]}]"
done

section "12. 保險絲"
echo "課程 repo HEAD 未變：$([ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] && echo yes || echo NO)"
