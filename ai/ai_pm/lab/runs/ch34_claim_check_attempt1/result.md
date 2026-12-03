這次逐條審查沒辦法完成：40 條裡只有 5 條有證據讀得到。證據索引指到的 28 個檔案，工作目錄裡只有 `README.md` 和 `KEY_NUMBERS.md` 這兩個；`artifacts/` 和 `runs/` 底下的 26 個檔案，每一個用 Read 都回「檔案不存在」。我試了幾個上層目錄，都需要權限，沒有再往外找。腳本檢查時這些檔案可能還在；也可能是索引開頭寫的「相對於 `lab/` 的路徑」不等於這個工作目錄。

這 5 條判了，其餘 35 條標「無法判定」，沒有去猜。

## 1. 逐條判定表

| 宣稱 | 判定 | 說明 |
|---|---|---|
| C1 | 無法判定 | EV-01、EV-02 的檔案（`runs/ch34_upstream/cite_themes.txt`、`artifacts/themes.md`）讀不到 |
| C2 | 無法完整判定（前半支持） | 5.07%（319／6,293）有撐住；8.87% 的證據 `artifacts/baseline_numbers.json` 讀不到 |
| C3 | 無法判定 | `runs/ch38_queries/met15_mobile_conversion.txt` 讀不到 |
| C4 | 無法判定 | `artifacts/insights.md`、`runs/ch34_upstream/cite_insights.txt` 讀不到 |
| C5 | 無法判定 | 同上 |
| C6 | 無法判定 | `artifacts/problem-statement.md` 讀不到 |
| C7 | 無法判定 | `artifacts/options.md` 讀不到 |
| C8 | 無法判定 | `artifacts/options.md`、`runs/ch13_options/result.md`、`artifacts/options-review.md` 讀不到 |
| C9 | 無法判定 | `artifacts/options.md` 讀不到 |
| C10 | 無法判定 | `artifacts/data-classification.md` 讀不到 |
| C11 | 支持 | — |
| C12 | 支持 | — |
| C13 | 無法判定 | `artifacts/prd-v1.1-revision.md` 讀不到 |
| C14 | 無法判定 | `runs/ch32_compare/g01_compare.txt` 讀不到 |
| C15 | 無法判定 | `runs/ch32_compare/g01_compare.txt`、`runs/ch32_compare/x_breakdown.txt` 讀不到 |
| C16 | 無法判定 | `runs/ch32_compare/g02_name_leak_v1.txt`、`g02_name_leak_v2.txt` 讀不到 |
| C17 | 無法判定 | `runs/ch32_compare/x_breakdown.txt` 讀不到 |
| C18 | 無法判定 | 同上 |
| C19 | 無法判定 | `runs/ch32_compare/x_breakdown.txt`、`artifacts/version-comparison.md` 讀不到 |
| C20 | 無法判定 | `runs/ch32_compare/x_breakdown.txt` 讀不到 |
| C21 | 無法判定 | `runs/ch32_compare/x_breakdown.txt`、`artifacts/version-comparison.md` 讀不到 |
| C22 | 無法判定 | `runs/ch32_compare/x_breakdown.txt` 讀不到 |
| C23 | 無法判定 | `runs/ch32_compare/x_breakdown.txt`、`artifacts/testset-design.md` 讀不到 |
| C24 | 支持 | — |
| C25 | 無法判定 | `artifacts/launch-gates.md`、`runs/ch32_compare/p00_gate_check.txt` 讀不到 |
| C26 | 無法判定 | `artifacts/launch-decision.md`、`runs/ch32_compare/x_breakdown.txt` 讀不到 |
| C27 | 無法判定 | `runs/ch32_compare/x_breakdown.txt`、`artifacts/launch-gates.md`、`artifacts/launch-decision.md` 讀不到 |
| C28 | 無法判定 | `g02_name_leak_v1.txt`、`g02_name_leak_v2.txt`、`artifacts/launch-decision.md` 讀不到 |
| C29 | 無法判定 | `runs/ch26_proposal_numbers/proposal_numbers.txt` 讀不到 |
| C30 | 無法判定 | 同上 |
| C31 | 無法判定 | 同上 |
| C32 | 無法判定 | `artifacts/proposal.md`、`proposal_numbers.txt` 讀不到 |
| C33 | 無法判定 | `runs/ch27_pilot_queries/sample_size.txt` 讀不到 |
| C34 | 無法判定 | `artifacts/pilot-plan.md` 讀不到 |
| C35 | 無法判定 | `runs/ch32_compare/x_breakdown.txt`、`artifacts/version-comparison.md` 讀不到 |
| C36 | 無法完整判定（前半支持） | 98%、34 筆有撐住；「問題在 reply 的文字裡」的證據 `artifacts/taxonomy.md` 讀不到 |
| C37 | 無法判定 | `artifacts/launch-decision.md` 讀不到 |
| C38 | 無法判定 | `proposal_numbers.txt` 讀不到 |
| C39 | 無法判定 | `artifacts/launch-decision.md` 讀不到 |
| C40 | 無法判定 | `artifacts/taxonomy.md`、`artifacts/version-comparison.md`、`artifacts/launch-gates.md` 都讀不到 |

## 2. 讀得到但沒判完的兩條

讀得到的 5 條裡，沒有一條是「部分支持」或「不支持」。下面兩條只是判一半。

**C2（前半支持）**
- 證據原文（`KEY_NUMBERS.md`《B》）：「`MET-11 | 訂錯房重訂率 | 護欄 | 319 | 6293 | 5.07`」。這一節也寫了基準期是「2026-09-01 ~ 2026-11-30」，而且「全部是合成資料算出的數字」。
- 所以基準期、合成資料這個限定詞、5.07%（319／6,293）都對得上。
- 沒查到的：「跨時區會議是 8.87%」只引了 EV-04（`artifacts/baseline_numbers.json`），讀不到。《B》裡的 MET-16 是跨時區會議「占比」22.7%，不是重訂率，不能拿來代。
- 改法：等讀得到這個 json 再判，先不改。

**C36（前半支持）**
- 證據原文（`KEY_NUMBERS.md`《R》）：「`runs/analysis_v1` … `98/100（98%）`」。
- 證據原文（`KEY_NUMBERS.md`《F》）：「`100 筆；人判不通過 36，其中 det_pass 的 34 筆`」。
- 所以「確定性檢查 98% 通過，但仍要逐筆讀才看得到問題」有撐住。
- 沒查到的：「問題在 reply 的文字裡」靠的是 EV-19（`artifacts/taxonomy.md`），讀不到。
- 先提醒一點：索引幫 EV-19 引的片段是「`v1 的問題幾乎全在 reply 與 question 的文字裡`」。如果原文真的這樣寫，宣稱少了「question」和「幾乎」，可能會變成部分支持。這要讀到原檔才能確定。

## 3. 整體看法

這份案例有沒有把話說滿，現在還下不了結論。讀得到的 5 條（C2 前半、C11、C12、C24、C36 前半）都撐得住，限定詞也有帶：C2 寫了合成資料，C24 寫了模擬。但最容易說過頭的那幾條還沒查：因果歸屬（C19、C20、C21、C35）、離線和線上的區別（C14、C22、C23）、門檻判定（C25～C28）、商業數字（C29～C33）。它們的證據全在讀不到的 `runs/ch32_compare/`、`runs/ch26_proposal_numbers/` 和 `artifacts/` 裡。

還有一點要說：我在 `KEY_NUMBERS.md` 裡找《B》的時候，順帶讀到《V》《V4》《V5》《V6》《G》這幾節。它們看起來收了 `g01_compare.txt`、`g02_name_leak_v*.txt`、`x_breakdown.txt`、`p00_gate_check.txt` 的同一份腳本輸出。但那不是索引指的位置，你也要我只讀索引指到的節，所以我沒有拿來判。

要補完，有兩個做法：
- 把那 26 個檔案照索引的路徑放進工作目錄，或給我讀取它們實際所在目錄的權限。我會照同樣的格式把 35 條判完。
- 或者你同意，讓我暫時用 `KEY_NUMBERS.md` 這幾節代替對應的 run 檔，先判 C14～C23、C25～C28。判出來的結果我會標明是代用證據。