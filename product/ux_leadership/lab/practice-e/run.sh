#!/usr/bin/env bash
# 重現教材貼的輸出，約一分鐘。牙齒測試只抽樣，每類一種。完整的牙齒測試：node practice-e/check.mjs practice-e/solution/gate.mjs（約三分鐘）
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
G=practice-e/solution/gate.mjs; W=practice-e/solution/waivers.json
node practice-e/build_v2.mjs "$T/v2" >/dev/null
cp -R app/public "$T/app-worse"; sed -i.bak 's|<p><button class="btn" id="yes">|<p><label><input type="checkbox" checked style="width:auto"> 同時加購「會議錄影」，每月 300 元</label></p>&|' "$T/app-worse/upgrade.html"; rm "$T/app-worse/upgrade.html.bak"
cp -R app/public "$T/app-better"; cp ch20/public/upgrade.html "$T/app-better/"
# 量測彼此獨立，同時跑；判斷用 --replay 重看存檔，不必再量
node practice-e/check.mjs $G --sample --jobs 4 >"$T/check" 2>&1 & C=$!
P=(); for x in app/public:app ch14/public:ch14 "$T/v2:v2" "$T/app-worse:worse" "$T/app-better:better"; do node $G --public "${x%:*}" --json "$T/${x##*:}.json" >/dev/null 2>&1 & P+=($!); done
for c in ch30 ch32; do cp -R "$T/v2" "$T/only-$c"; cp $c/public/rooms.js "$T/only-$c/"; node $G --public "$T/only-$c" --only axe,control,vitals --json "$T/only-$c.json" >/dev/null 2>&1 & P+=($!); done
node practice-e/check.mjs practice-e/starter/gate.mjs --quick >"$T/starter" 2>&1 & P+=($!)
for p in "${P[@]}"; do wait "$p" || true; done
look() { local want=$1 rc=0; shift; node $G "$@" || rc=$?; echo "  （結束碼 ${rc}）"; [ "$rc" -eq "$want" ] || { echo "預期是 ${want}"; exit 1; }; }
echo "== 現行 app"; look 1 --replay "$T/app.json"
echo "== ch14 版：好看，表單行為也對"; look 1 --replay "$T/ch14.json"
echo "== v2，帶一筆豁免"; look 0 --replay "$T/v2.json" --waivers $W
echo "== 同一份 v2，兩個月後"; look 1 --replay "$T/v2.json" --waivers $W --today 2027-01-30
echo "== 現行 app 的導入：先存基準線"; B="$T/baseline.json"; look 0 --replay "$T/app.json" --init "$B"
echo "-- 還沒有人簽"; look 1 --replay "$T/app.json" --baseline "$B" | tail -4
sed -i.bak 's|"owner": ""|"owner": "前端組長"|; s|"approver": ""|"approver": "CTO"|; s|"due": ""|"due": "2027-02-26"|' "$B"
echo "-- 簽了，產品沒動"; look 0 --replay "$T/app.json" --baseline "$B" | sed -n '1,11p;/結束碼/p'
echo "-- 有人多加一個預先勾選的加購"; look 1 --replay "$T/worse.json" --baseline "$B" | sed -n '1,2p;/擋下/,/upgrade/p;/基準線/p;/結束碼/p'
echo "-- 換上 ch20 的方案頁"; look 0 --replay "$T/better.json" --baseline "$B" | sed -n '1p;/基準線/p;/結束碼/p'
look 0 --replay "$T/better.json" --baseline "$B" --tighten
echo "-- 收緊之後，又退回原來的方案頁"; look 1 --replay "$T/app.json" --baseline "$B" | sed -n '1,2p;/擋下/,/upgrade/p;/基準線/p;/結束碼/p'
echo "== 合併 rooms.js：直接拿一章的檔案蓋過去"
for c in ch30 ch32; do echo "-- 用 $c 的"; look 1 --replay "$T/only-$c.json" | sed -n '/擋下/p'; done
echo "== 起點"; sed -n '/該紅該綠/,/判斷規則/p;$p' "$T/starter"
echo "== 驗收參考解答"; wait $C || { cat "$T/check"; exit 1; }; cat "$T/check"
