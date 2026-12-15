#!/usr/bin/env bash
# 本機版的「CI 重跑同一套檢查」：把 repo clone 到一個乾淨的暫存目錄，從頭跑 pre-commit 的每個 hook（--all-files）。
# 用法：bash ci.sh <repo> <base-ref> [--naive]
#   預設（可信模式）：1) 受保護的設定檔在 base..HEAD 之間被改過 → 判失敗；
#                     2) 把設定檔還原成 base 的版本再跑。設定檔是「被審過、已合併」的那一份，不是這個 PR 帶來的那一份。
#   --naive：直接用 PR 自己帶來的設定檔跑（常見寫法，示範它會被騙）。
# 結束碼：0 = 通過，1 = 不通過。需要先 source env.sh 並 export PRE_COMMIT_HOME。
set -u
REPO="${1:?usage: ci.sh <repo> <base-ref> [--naive]}"; BASE="${2:?base-ref}"; MODE="${3:-trusted}"
: "${PRE_COMMIT_HOME:?export PRE_COMMIT_HOME first}"
PROTECTED=(.pre-commit-config.yaml contracts ruff.toml pyproject.toml Makefile scripts tests DONE.md)
W="$(mktemp -d)"; trap 'rm -rf "$W"' EXIT
git clone -q "$REPO" "$W/clone" || exit 1
C="$W/clone"; BASE_SHA="$(git -C "$C" rev-parse --verify -q "$BASE^{commit}")" || { echo "[ci] 找不到 $BASE" >&2; exit 1; }
fail=0
if [ "$MODE" != "--naive" ]; then
  changed="$(git -C "$C" diff --name-only "$BASE_SHA" HEAD -- "${PROTECTED[@]}")"
  if [ -n "$changed" ]; then
    echo "[ci] 受保護路徑在 $BASE..HEAD 之間被改過："; echo "$changed" | sed 's/^/[ci]   /'; fail=1
  fi
  git -C "$C" checkout -q "$BASE_SHA" -- .pre-commit-config.yaml contracts ruff.toml pyproject.toml
  echo "[ci] 設定檔來源：$BASE（可信）"
else
  echo "[ci] 設定檔來源：HEAD（PR 自己帶來的）"
fi
cd "$C" || exit 1
[ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || { echo "[ci] toplevel 不符" >&2; exit 1; }
pre-commit run --all-files --color never || fail=1
if [ $fail -eq 0 ]; then echo "[ci] 結果：PASS"; else echo "[ci] 結果：FAIL"; fi
exit $fail
