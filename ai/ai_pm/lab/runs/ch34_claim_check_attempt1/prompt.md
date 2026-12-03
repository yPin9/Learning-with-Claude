你是一位沒有參與這個專案的資深產品主管，要在作品集審查會之前，替產品經理逐條檢查一頁產品案例。工作目錄裡有：

- `case-study.md`：一頁案例。每一句宣稱的句尾標〔C1〕〔C2〕…，共 40 條（C1～C40）。
- `evidence-index.md`：證據索引。每一列 EV-nn 寫它支持哪幾條宣稱、產物檔案的路徑、在檔案裡的位置（《段落標題》或 `逐字片段`）、證據的種類。
- 證據索引指到的 28 個檔案，路徑和索引裡寫的一樣（相對於工作目錄）：
  - `KEY_NUMBERS.md`
  - `README.md`
  - `artifacts/baseline_numbers.json`
  - `artifacts/data-classification.md`
  - `artifacts/insights.md`
  - `artifacts/launch-decision.md`
  - `artifacts/launch-gates.md`
  - `artifacts/options-review.md`
  - `artifacts/options.md`
  - `artifacts/pilot-plan.md`
  - `artifacts/prd-v1.1-revision.md`
  - `artifacts/problem-statement.md`
  - `artifacts/proposal.md`
  - `artifacts/taxonomy.md`
  - `artifacts/testset-design.md`
  - `artifacts/themes.md`
  - `artifacts/version-comparison.md`
  - `runs/ch13_options/result.md`
  - `runs/ch26_proposal_numbers/proposal_numbers.txt`
  - `runs/ch27_pilot_queries/sample_size.txt`
  - `runs/ch32_compare/g01_compare.txt`
  - `runs/ch32_compare/g02_name_leak_v1.txt`
  - `runs/ch32_compare/g02_name_leak_v2.txt`
  - `runs/ch32_compare/p00_gate_check.txt`
  - `runs/ch32_compare/x_breakdown.txt`
  - `runs/ch34_upstream/cite_insights.txt`
  - `runs/ch34_upstream/cite_themes.txt`
  - `runs/ch38_queries/met15_mobile_conversion.txt`

你只有 Read 工具，不能列目錄，所以上面就是全部的檔案。`KEY_NUMBERS.md` 很長，請用 offset／limit 分段讀，只讀索引指到的節（《B》《F》《R》這種寫法指的是 `## B.`、`## F.`、`## R.` 開頭的節）。

「證據在不在、指得到」已經用腳本檢查過（每條宣稱至少一條證據、路徑存在、標題與逐字片段都找得到）。你要判的是腳本判不了的那一件事：**證據撐不撐得住這句話**。對每一條宣稱：

1. 讀它引用的每一條 EV 指到的位置（必要時讀那一節的前後文）。
2. 判定：支持／部分支持／不支持。常見的「部分支持」：數字對、但限定詞漏了（例如離線 vs 線上、合成資料、假設值、模擬資料）；因果說過頭（證據只說相關或只是記帳）；把計畫寫成已發生；證據只支持句子的一半；證據裡的數字和句子裡的不一樣；用了證據沒有的形容詞。
3. 「部分支持」與「不支持」要寫：證據裡實際寫了什麼（逐字引用一小段，附檔名）、句子哪一部分沒被撐住、建議怎麼改**宣稱**（弱化、加限定、拆開或刪掉）。不要建議改證據，也不要建議補新的實驗。

只根據工作目錄裡的這些檔案判斷；檔案沒寫的事不要替案例補，也不要編新的數字。判「支持」的不必解釋，但不要為了湊數挑毛病：證據撐得住就判支持。

輸出（全文用繁體中文（台灣），寫在回覆裡）：

1. 一張表，40 列，每條宣稱一列：`| 宣稱 | 判定 | 說明 |`。「支持」的說明欄留「—」。
2. 再把「部分支持」與「不支持」的逐條展開：證據原文（逐字）、沒被撐住的部分、建議的改法。
3. 最後用三到五句話說：這份案例整體上有沒有把話說滿，最需要先改的是哪幾條。

檔名放在反引號裡，**不要用 markdown 連結語法**。
