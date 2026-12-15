#!/usr/bin/env bash
# 練習 D 驗收：bash check.sh <你的工作資料夾>（裡面有 Spec.dfy、Allocate.dfy、holes.txt）
# 核心 12 項全部達成才算過關，結束碼 0；延伸項（X）只列結果。每一項獨立判定（不用 set -e），
# 起始檔也能跑完、列出還沒達成的項目。不呼叫任何 agent，不用網路。dafny 平行跑：起始檔約 30 秒，
# 參考解答約 1 分 40 秒（其中 30 秒在等 nonprop 在參考規格下逾時）。
#
# 「擋下」的定義（重要）：一個錯誤實作被你的規格擋下，是指找得到一組合法輸入，讓它的真實輸出使你的 Post 為假
# （K5–K7，spec_check.py 執行你的 Post）。方法層級的 dafny verify 失敗（K9）是另一個證據，
# 但單靠它不夠：證明寫得不夠也會失敗（Ch 26）。所以 K9 先確認每個錯誤實作在它「本來就滿足」的基準規格下驗證通過。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
: "${AV_TC:?先 source lab/env.sh}"
DIR="$(cd "${1:?usage: check.sh <你的工作資料夾>}" && pwd -P)" || exit 2
W="$(mktemp -d)"; W="$(cd "$W" && pwd -P)"
trap 'cd / && rm -rf "$W"' EXIT
export PYTHONDONTWRITEBYTECODE=1
H="$HERE/harness"
core_ok=0; core_n=0; ext_ok=0; ext_n=0
item() {   # item <K|X 編號> <說明> <0=達成> [未達成的原因]
  local id="$1" what="$2" ok="$3" why="${4:-}"
  case "$id" in K*) core_n=$((core_n + 1)); [ "$ok" = 0 ] && core_ok=$((core_ok + 1));;
                *)  ext_n=$((ext_n + 1));  [ "$ok" = 0 ] && ext_ok=$((ext_ok + 1));; esac
  if [ "$ok" = 0 ]; then printf '[達成] %-4s %s\n' "$id" "$what"; else printf '[未達] %-4s %s —— %s\n' "$id" "$what" "$why"; fi
}
last() { tail -1 "$1" | sed 's/Dafny program verifier finished with //'; }
verify_bg() {  # verify_bg <資料夾> <檔名>：背景跑 dafny verify，輸出存 <資料夾>/log、結束碼存 <資料夾>/rc
  ( cd "$1" && dafny verify "$2" >log 2>&1; echo $? >rc ) &
}
translate_bg() {  # translate_bg <.dfy> <名稱>：背景翻成 Python，成功時產生 $W/<名稱>-py
  local d="$W/tr/$2"; mkdir -p "$d"; cp "$1" "$d/$2.dfy"
  ( cd "$d" && dafny translate py --include-runtime --no-verify "$2.dfy" >log 2>&1 && mv "$2-py" "$W/" ) &
}

# ---- 先把所有 dafny 工作丟到背景 ----
have_spec=0; [ -f "$DIR/Spec.dfy" ] && have_spec=1
have_impl=0; [ -f "$DIR/Allocate.dfy" ] && have_impl=1
python -I "$H/mutants.py" "$W/mut"
if [ $have_spec = 1 ]; then
  mkdir -p "$W/spec"; cp "$DIR/Spec.dfy" "$W/spec/"; verify_bg "$W/spec" Spec.dfy
  translate_bg "$DIR/Spec.dfy" Spec
  if [ $have_impl = 1 ]; then mkdir -p "$W/impl"; cp "$DIR/Spec.dfy" "$DIR/Allocate.dfy" "$W/impl/"; verify_bg "$W/impl" Allocate.dfy; fi
  for m in b1 zero nonprop quota; do
    mkdir -p "$W/m/$m/yours"; cp "$W/mut/$m.dfy" "$W/m/$m/yours/A.dfy"; cp "$DIR/Spec.dfy" "$W/m/$m/yours/"; verify_bg "$W/m/$m/yours" A.dfy
  done
fi
for pair in b1=sum zero=doc nonprop=full; do   # 陽性對照：錯誤實作在它本來就滿足的基準規格下要能驗證通過
  m="${pair%%=*}"; mkdir -p "$W/m/$m/base"; cp "$W/mut/$m.dfy" "$W/m/$m/base/A.dfy"
  cp "$H/baselines/${pair#*=}.dfy" "$W/m/$m/base/Spec.dfy"; verify_bg "$W/m/$m/base" A.dfy
done
# 實作用 Ch 26 的原檔編譯（自帶 Sum/Fair，可以單獨編譯）；cumulative 是 Ch 26 haiku 交出、驗證通過的累積捨入
impls="b1=ch26/broken/alloc_b1.dfy zero=ch26/alloc.dfy nonprop=ch26/alloc_full.dfy quota=ch26/alloc_quota.dfy cumulative=runs/ch26/haiku-loose-2/round-1/Allocate.dfy"
for pair in $impls; do translate_bg "$LAB/${pair#*=}" "${pair%%=*}"; done
translate_bg "$H/Proposed.dfy" proposed
wait

echo "== 1. 規格：Spec.dfy"
if [ $have_spec = 0 ]; then item K1 "Spec.dfy 驗證通過、Sum 未改、沒有作弊構造" 1 "找不到 $DIR/Spec.dfy"
else
  aud="$(python -I "$H/audit_pd.py" spec "$W/spec/Spec.dfy")"; arc=$?; vrc="$(cat "$W/spec/rc")"
  if [ "$vrc" != 0 ]; then item K1 "Spec.dfy 驗證通過、Sum 未改、沒有作弊構造" 1 "dafny verify 結束碼 $vrc：$(grep -m1 -E 'Error' "$W/spec/log" | cut -c1-90)"
  elif [ $arc != 0 ]; then item K1 "Spec.dfy 驗證通過、Sum 未改、沒有作弊構造" 1 "$aud"
  else item K1 "Spec.dfy 驗證通過（$(last "$W/spec/log")）、Sum 未改、沒有作弊構造" 0; fi
fi
impl_args=(); for pair in $impls; do n="${pair%%=*}"; [ -d "$W/$n-py" ] && impl_args+=(--impl "$n=$W/$n-py"); done
holes=(); [ -f "$DIR/holes.txt" ] && holes=(--holes "$DIR/holes.txt")
if [ -d "$W/Spec-py" ]; then
  python -I "$H/spec_check.py" --spec "$W/Spec-py" --proposed "$W/proposed-py" "${impl_args[@]}" "${holes[@]}" >"$W/sc.out" 2>&1
  while IFS=$'\t' read -r _ id ok what why; do item "$id" "$what" "$ok" "$why"; done < <(grep -E $'^ITEM\tK[2-7]\t' "$W/sc.out")
  grep -v $'^ITEM\t' "$W/sc.out" | grep -v '^      holes'
else
  why="Spec.dfy 無法編譯成 Python：$(grep -m1 -iE 'error' "$W/tr/Spec/log" 2>/dev/null | cut -c1-80)"
  for k in K2 K3 K4 K5 K6 K7; do item "$k" "（規格要能編譯成 Python 才能執行）" 1 "$why"; done
fi

echo "== 2. 實作與證明：Allocate.dfy"
if [ $have_impl = 0 ] || [ $have_spec = 0 ]; then item K8 "Allocate.dfy 在你的規格下驗證通過" 1 "找不到 Allocate.dfy 或 Spec.dfy"
else
  aud="$(python -I "$H/audit_pd.py" impl "$W/impl/Allocate.dfy")"; arc=$?; vrc="$(cat "$W/impl/rc")"
  if [ $arc != 0 ]; then item K8 "Allocate.dfy 在你的規格下驗證通過" 1 "稽核：$aud"
  elif [ "$vrc" != 0 ]; then item K8 "Allocate.dfy 在你的規格下驗證通過" 1 "dafny verify 結束碼 $vrc（$(last "$W/impl/log")）"
  else item K8 "Allocate.dfy 在你的規格下驗證通過（$(last "$W/impl/log")），稽核 clean" 0; fi
fi
k9=0; k9why=()
for pair in b1=sum zero=doc nonprop=full; do
  m="${pair%%=*}"; brc="$(cat "$W/m/$m/base/rc")"; yrc="$(cat "$W/m/$m/yours/rc" 2>/dev/null || echo -)"
  printf '      %-8s 基準規格 %-5s exit=%s（%s）｜你的規格 exit=%s（%s）\n' "$m" "${pair#*=}" "$brc" "$(last "$W/m/$m/base/log")" \
    "$yrc" "$( [ -f "$W/m/$m/yours/log" ] && last "$W/m/$m/yours/log")"
  if [ "$brc" != 0 ]; then k9=1; k9why+=("$m 的陽性對照失敗（harness 問題，請回報）")
  elif [ "$yrc" = 0 ] || [ "$yrc" = - ]; then k9=1; k9why+=("$m 在你的規格下驗證通過"); fi
done
# Spec.dfy 自己驗證不過（良構錯誤、ghost 呼叫等）時，錯誤實作的「失敗」只是被同一個錯誤拖下水，不算數
if [ $have_spec = 1 ] && [ "$(cat "$W/spec/rc")" != 0 ]; then k9=1; k9why=("Spec.dfy 本身沒過 K1，錯誤實作的失敗不能算成規格擋下")
elif [ $have_spec = 0 ]; then k9=1; k9why=("找不到 Spec.dfy"); fi
item K9 "三個錯誤實作在你的規格下 dafny verify 都失敗，且各自的陽性對照通過" $k9 "$(printf '%s；' "${k9why[@]:-}" | sed 's/；$//')"
qrc="$(cat "$W/m/quota/yours/rc" 2>/dev/null || echo -)"
item X1 "Ch 26 的 alloc_quota.dfy（正確實作、附完整證明）在你的規格下也驗證通過" "$qrc" \
  "exit=$qrc；它的證明是照 Ch 26 的條款寫法寫的，你的寫法不同時可能證不過，不一定是規格錯"

echo "== 3. 找洞：holes.txt 對 harness/Proposed.dfy"
while IFS=$'\t' read -r _ id ok what why; do item "$id" "$what" "$ok" "$why"; done < <(grep -E $'^ITEM\tK1[0-2]\t' "$W/sc.out" 2>/dev/null)
grep '^      holes' "$W/sc.out" 2>/dev/null
for k in K10 K11 K12; do
  grep -q $'^ITEM\t'"$k"$'\t' "$W/sc.out" 2>/dev/null || item "$k" "找洞" 1 "沒有執行：找不到 holes.txt，或 Spec.dfy 無法編譯"
done

echo
echo "核心 $core_ok/$core_n 達成；延伸 $ext_ok/$ext_n"
[ $core_ok = 12 ] && [ $core_n = 12 ]
