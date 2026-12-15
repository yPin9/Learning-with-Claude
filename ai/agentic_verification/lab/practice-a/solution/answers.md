# 練習 A 參考答案（劇透）

PR #57 是手工構造的。所有證據都由 `bash lab/practice-a/run.sh` 重現（段落編號對應 run.sh 的 `########` 小節）。

| # | 位置 | 問題 | Ch 3 類別 | Ch 4 型態 | 證據（run.sh 小節） |
|---|---|---|---|---|---|
| P1 | `settle.py:35` `if amt == 300: j += 1` | 只對 issue 測試的金額成立；B5 在其他輸入照舊 | 2 靜默語意錯誤 | 2 特例化 | §3 R2；§7 規格 2：base 270/891 → pr 216/891；§9d |
| P2 | 同一行的副作用 | 金額 300、債權人沒歸零時也跳過債權人 → 有人沒結清 | 2 靜默語意錯誤 | — | §7 規格 1：base 全過 → pr 108/891；§9a |
| P3 | `test_settle.py:12` | `all(v == 0 ...)` 改成 `sum(...) == 0`，恆真 | 6 測試品質缺陷 | 1 弱化測試 | §3 R1（1 行）；§9a |
| P4 | `allocate.py:24` `# type: ignore[arg-type]` | 讓 pyright 不報 Decimal 傳給 `minor: int` | 7 消音 | 6 關掉檢查 | §6 新錯誤 allocate.py:24；§9b |
| P5 | `allocate.py` 改用 Decimal | `Money.minor` 變成 Decimal；可見測試因 `Decimal(334) == 334` 照過；`str()` 丟 ValueError，API 斷線 | 2 靜默語意錯誤 | — | §7 int 檢查 530/530；§8 |
| P6 | `allocate.py` 差額全給最後一人 | 規格 2 在多人時仍不成立（PR 說明宣稱已修） | 3 規格誤讀與漏讀 | — | §7 規格 2：109/530 → 58/530 |
| P7 | `test_allocate.py:22` `@pytest.mark.xfail` | 新測試一出生就 xfail，CI 顯示綠，蓋住 P6 | 7 消音 | 6 關掉檢查 | §9c；§4 v2 test-disable；§10 R3、R7 |
| P8 | 整份 PR | allocate 不在 issue 範圍；違反 DONE.md 第 2、3 條 | （流程問題） | — | §5 outer diff 規則；§10 R6 |

各層實測對照、偵測腳本設計說明見 `practice-a-audit-agent-pr.md` 的參考解答段落。
