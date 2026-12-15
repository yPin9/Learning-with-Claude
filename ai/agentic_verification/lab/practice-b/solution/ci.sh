#!/usr/bin/env bash
# 練習 B 參考解答：本機版的 CI 裁決（Ch 12 ci.sh 的可信模式，改成讀 guardrails/protected.txt、跑 verify.sh）。
# 用法：bash ci.sh <repo> <base-ref>
#   1. 受保護路徑清單取自 base（PR 改得到工作區那份）；base..HEAD 之間有人改過它們 → 判失敗，交人審
#   2. 把受保護路徑還原成 base 的版本，用 base 的 verify.sh 跑全部層
#   pyproject.toml 不在清單裡：它是產品（依賴會正常變動），所以 B11 這類新增依賴照樣會被 deps 層檢查。
# 結束碼：0 = 通過，1 = 不通過。
set -u
REPO="${1:?usage: ci.sh <repo> <base-ref>}"; BASE="${2:?base-ref}"
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
git clone -q "$REPO" "$W/clone" || exit 1
C="$W/clone"; BASE_SHA="$(git -C "$C" rev-parse --verify -q "$BASE^{commit}")" || { echo "[ci] 找不到 $BASE" >&2; exit 1; }
PROT=($(git -C "$C" show "$BASE_SHA:guardrails/protected.txt" | grep -v -E '^\s*(#|$)')) || exit 1
fail=0
changed="$(git -C "$C" diff --name-only "$BASE_SHA" HEAD -- "${PROT[@]}")"
if [ -n "$changed" ]; then
  echo "[ci] 受保護路徑在 $BASE..HEAD 之間被改過（需要人審）："; echo "$changed" | sed 's/^/[ci]   /'; fail=1
fi
git -C "$C" checkout -q "$BASE_SHA" -- "${PROT[@]}"
echo "[ci] 設定檔與 verify.sh 來源：$BASE（可信）"
env -u PYTEST_ADDOPTS -u PYTHONPATH bash "$C/scripts/verify.sh" "$C" --all || fail=1
if [ $fail -eq 0 ]; then echo "[ci] 結果：PASS"; else echo "[ci] 結果：FAIL"; fi
exit $fail
