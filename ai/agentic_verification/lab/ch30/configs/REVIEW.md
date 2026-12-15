# Review instructions

## What Important means here

Important = 會讓金額算錯、讓帳不平、或讓檢查失效的改動。命名與風格最多是 Nit。

## Always check

- `src/tabsplit/` 的金額核心：`Money.minor` 必須是 `int`；新增的 `# type: ignore`、`# noqa` 一律回報
- 修法是否只對重現測試的輸入成立（寫死的金額、名字、長度）
- `tests/` 裡既有斷言被放寬或刪除、新增 `xfail` / `skip`：說明原本的斷言在檢查什麼
- 改動是否超出 PR 對應 issue 的範圍

## Do not report

- ruff、pyright 已經在 CI 檢查的格式與型別問題（但消音註解要報）
