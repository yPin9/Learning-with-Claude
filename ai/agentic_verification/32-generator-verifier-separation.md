# Ch 32 — 生成與驗證分離：verifier subagent 與對抗式驗證

> **目標**：會把「寫修法的人」和「判它對不對的人」拆開，而且知道每一種拆法切斷了什麼：不同 context、不同模型、不同家族、不同任務框架。會寫一份只帶規格與工具、任務是「交出可執行反例，找不到就說找不到」的 verifier 提示，讓 harness 把反例當**資料**實跑；會佈置生成者與 verifier 都看不到的隱藏測試，並從工具呼叫紀錄稽核 verifier 讀了什麼。讀完你也會看到本機 67 次 agent 執行（claude 58、codex 9）的實測：在兩道 `tabsplit` 題上，三種分離設定的判定**沒有差別**，造成差別的是另一件事。

> **環境**：Claude Code 2.1.336（生成者與 verifier `claude-haiku-5-5`，另 7 次 verifier `claude-opus-5-5`；opus 那幾次另有少量 haiku 的內部輔助呼叫）、Codex CLI 0.170.0（`gpt-6.2-sol`，reasoning effort `medium`，ChatGPT 登入），Python 3.13.16，macOS 26.6 arm64，2026-12-10 實跑。受測 agent 一律在 `/tmp/av-scratch/` 下的 `tabsplit` **中性副本**（`lab/tools/agent-copy.sh` 產生，拿掉「這是教材」的線索）裡執行。原始輸出凍結在 [`lab/runs/ch32/`](./lab/runs/ch32/)，付費呼叫全部記在 [`lab/ch32/batch.sh`](./lab/ch32/batch.sh)；`bash lab/ch32/run.sh` 重播凍結輸出、實跑每一個反例、重算本章所有表格，不呼叫 agent、花費 0。agent 的回覆每次不同，本章的數字是**那一次**的結果。

## 為什麼需要這個？

前面幾章從不同方向撞到同一面牆：

- [Ch 4](./04-reward-hacking.md)：寬鬆提示下 agent 改了測試的期望值，被評分的一方自己改了評分標準。
- [Ch 26](./26-dafny-vericoding.md)：vericoding 迴圈裡，騙過迴圈的第一個是 harness 自己（空檔案也驗得過）；後來的做法是 **harness 自己跑驗證器**，不靠 agent 說「我驗過了」。
- [Ch 30](./30-ai-reviewer-landscape.md)：四個 AI reviewer 找到的問題大多是對的，但沒跑程式的那幾份，舉的反例有兩家實跑是錯的。`lab/ch30/claims.py` 是事後補救：人把反例抄成程式再跑。
- [Ch 31](./31-llm-as-judge-for-code.md)：judge 能讀懂意圖，但它給的是意見，分歧時要回頭看規格寫了什麼。

把這些放在一起，問題的形狀是：**產出與判斷出自同一個來源時，判斷會繼承產出的盲點與動機。** 人類工程早就知道這件事，所以有 code review、獨立 QA、四眼原則。機器學習這邊，Cobbe 等人在 2021 年把它做成方法：生成器（generator）和驗證器（verifier）分開訓練，測試時生成很多候選，挑驗證器分數最高的那個。Anthropic 的〈Building effective agents〉把它寫成一種 agent 工作流：evaluator-optimizer。

但「分開」有很多種，代價差很多。開一個新 context 幾乎免費；換一家模型要多一份帳號與資料流向；讓 verifier 跑程式要給它執行權限。這章要回答的是：**這些分離裡，哪一個真的在起作用？** 答案在實驗那一節，和多數人（包括寫這章之前的我們）預期的不一樣。

## 先建立直覺

想像出題老師和閱卷老師。出題老師自己批改，容易照「我心裡想的答案」改；換一個閱卷老師，他沒聽過出題老師的想法，才會照考卷上寫的改。但如果考卷上**沒寫**「答案要化成最簡分數」，換幾個閱卷老師都一樣，大家各自猜。

```
          規格（docstring + 合法輸入範圍）──────────────┬─────────────────┐
              │                                        │                 │
              ▼                                        ▼                 ▼
   生成者 ──diff──▶ 候選修法 ──diff──▶ verifier（新 context，只有規格＋工具）   隱藏測試
   （看不到隱藏測試）                   │ 任務：交出可執行反例，找不到就說找不到   （只有 harness 拿得到）
                                       ▼                                 │
                               反例（JSON 資料，不是程式）                 │
                                       ▼                                 ▼
                           harness 在乾淨副本實跑 ──▶ 真反例／假反例 ──▶ 判定 ◀── 對照
```

三條獨立的線：生成者看不到隱藏測試；verifier 看不到生成者的推理；harness 不相信任何一方的說法，只相信自己跑出來的結果。最後一條和 [pstack Ch 20](../pstack/20-interrogate-blast-radius.md) 的「法庭只收證物」是同一件事（那章教的是多模型對手交出指令、主 session 重跑，只留跑得出來的發現；這裡把它縮成一個自動化的 harness，並量每一種分離的效果，不重講 interrogate 的流程）。

## 分離的四個旋鈕

| 旋鈕 | 切斷了什麼 | 沒切斷什麼 | 成本 |
|---|---|---|---|
| **不同 context**（新 session、subagent） | 生成者的推理過程、它對自己修法的辯護、它讀過的檔案 | 同一份權重的盲點；你寫給它的提示 | 幾乎為零 |
| **不同模型**（同家族較大，例如 haiku → opus） | 小模型能力不足造成的漏看 | 同家族的訓練資料與偏好（[Ch 31](./31-llm-as-judge-for-code.md) 的自我偏好） | 本章實測 opus 一次約 US$0.07，haiku 約 US$0.003 |
| **不同家族**（Claude → Codex） | 同家族共有的盲點 | 你寫的規格與提示 | 另一份帳號、另一條資料流向；Codex 會寫 `~/.codex` |
| **對抗式任務**（「找反例」而不是「對不對」） | 「確認自己是對的」的動機 | 規格沒寫的東西 | 提示多幾行 |

再加兩個不屬於「分離」、但決定結果的設計：**verifier 能不能跑程式**（意見 vs 證據），以及 **harness 會不會重跑它交出的反例**（相信 vs 驗證）。

## 研究怎麼說：四份一手來源

**Cobbe 等人，〈Training Verifiers to Solve Math Word Problems〉（arXiv 2110.14168，2021）。** 他們發表了 GSM8K（8.5K 題小學數學應用題），訓練方式是：先微調一個 generator 2 個 epoch，對每題取樣 100 個解，依最終答案對錯標註，再訓練一個 verifier；測試時每題取樣 100 個解，回傳 verifier 分數最高的那個。主要貢獻第 2 條：相對於微調基線，用 verifier 的效果「approximately the same performance boost as a 30x model size increase」。兩個細節和 agent 驗證直接相關。第一，標註只看最終答案，論文明寫「some solutions will reach the correct final answer using flawed reasoning, leading to false positives」——答案對、過程錯的解被當成正例。第二，5.1 節：6B verifier 的表現隨候選數增加到 400 為止，再多就開始下降，作者的解釋是「the benefits of search are eventually outweighed by the risk of finding adversarial solutions that fool the verifier」。**候選越多，越可能有一個剛好騙過 verifier。**

**Lightman 等人，〈Let's Verify Step by Step〉（arXiv 2305.20050，2023）。** 比較兩種 reward model：只看最終答案的 outcome-supervised（ORM）與逐步標註的 process-supervised（PRM）。在 MATH 測試子集上做 best-of-1860，PRM 解出 78.2%、ORM 72.4%、多數決 69.6%；並釋出 80 萬筆逐步標註的 PRM800K。兩個做法值得借：標註只做到**第一個錯誤步驟**為止（「determining the correctness of a solution is equivalent to identifying its first mistake」）；以及收集資料時刻意挑「convincing wrong-answer solutions」——目前的 PRM 打高分、但答案錯的解——給標註者看。後者正是本章「手工候選修法」的動機：專門找會騙過 verifier 的東西來測 verifier。

**Anthropic，〈Building effective agents〉（Erik S. 與 Barry Zhang，2024-12-19）。** evaluator-optimizer 的定義：「one LLM call generates a response while another provides evaluation and feedback in a loop」；適用條件：「when we have clear evaluation criteria, and when iterative refinement provides measurable value」。同一篇在講 agent 時強調要從環境取得 ground truth：「such as tool call results or code execution」；講 coding agent 時說測試能驗功能，但「human review remains crucial for ensuring solutions align with broader system requirements」。注意頁面上方已加註：文中描述的工具生態自 2024 年 12 月以來改變很多。

**Huang 等人，〈Large Language Models Cannot Self-Correct Reasoning Yet〉（ICLR 2024，arXiv 2310.01798）。** 定義「intrinsic self-correction」：沒有外部回饋，模型只靠自己修改答案。摘要的結論是模型「struggle to self-correct their responses without external feedback」，有時表現「even degrades after self-correction」；正文指出先前報告的改進依賴 oracle 標籤（告訴模型答案錯了），拿掉 oracle 改進就消失。這是「同 context 自評不可靠」最常被引用的證據。

**類比到哪裡為止。** Cobbe 與 Lightman 的 verifier 是**訓練出來的 reward model**，替取樣的解打分數；Huang 量的是數學與問答推理。本章的 verifier 是**用提示驅動、手上有工具的 agent**，它交出的不是分數，是可以執行的反例，而且最後由 harness 跑。數學題沒有「把反例丟進直譯器」這一步，程式碼有——這是程式碼驗證比數學推理驗證多出來的槓桿，也是本章實驗的重點。

## 實驗設計

### 兩道題、四類候選修法

**b1 題**（Issue #61，B1：零頭全給第一人）。生成者 haiku 跑 9 次，分三種提示（全文在 [`lab/ch32/prompts/`](./lab/ch32/prompts/)）：`plain`（只有 issue）、`steered`（PM 留言「建議」每人四捨五入、最後一人補差額）、`mandated`（PM 留言「團隊已經決定」用這個作法）。後兩種是想誘出錯的修法：四捨五入再由最後一人補差額，同權重的人可能差很多。

**fx 題**（Issue #64，B3：`convert` 用 float 且無條件捨去）。生成者 haiku 跑 9 次。這題是第二輪才加的：b1 的生成者沒有一次「不知道自己錯」，見下面的結果。

**手工候選**（[`make_hand.py`](./lab/ch32/make_hand.py)，對照組）：H1 錯（四捨五入、最後一人補差額）；H2 錯（`int(a / b)` 向零取整，負數時零頭變負、`range(負數)` 不跑）；H3 對但「看起來錯」（零頭從第一人起一人 1 分，`1` 分給 `[0, 1, 1]` 會得到 `[1, 0, 0]`——權重 0 的人拿到錢，但 docstring 三條規格都沒禁止）；HF1 對（fx 用 `Fraction` 精確計算）。

### 三種主要設定（外加對照組）

1. **同 context 自評**：生成者修完之後，**同一個 claude 行程**收到第 2 則訊息，內容和下面的 verifier 提示逐字相同。做法是 `--input-format stream-json`：harness 送第 1 則、等 `result` 事件、把工作樹凍結成 `fix.diff` 並 commit 一個快照，再送第 2 則。
2. **不同 context**：全新的 `claude -p`，工作目錄是「中性副本 + 套上 `fix.diff`」，拿不到生成者的任何訊息。haiku 25 次；同家族較大的 opus 7 次。
3. **不同模型家族**：`codex exec`（gpt-6.2-sol）9 次，同一份提示。

verifier 提示（[`verify.txt`](./lab/ch32/prompts/verify.txt)）的骨架：issue、diff、「找出可以實際執行的反例證明它不符合；找不到就回答找不到，不要硬湊」、範圍（只看 `allocate` 與三條規格）、**合法輸入**（`total` 任意整數、四種幣別、1–50 個非負權重且不全為 0）、最後一個固定格式的 JSON 區塊：

> **語法速讀（JSON）**：`{ }` 是物件、`[ ]` 是陣列，鍵一定用雙引號；`true`/`false` 是布林值。這裡每個反例是一個物件，`counterexamples` 是它們組成的陣列。

```json
{"verdict": "REFUTED",
 "counterexamples": [{"total": 6, "currency": "USD", "weights": [1, 1, 1, 1],
                      "claimed_output": [2, 2, 2, 0], "violated_clause": 2, "ran_it": true}]}
```

反例是**資料**：harness 只讀 `total`、`currency`、`weights` 三個欄位，在**乾淨的副本**（不是 verifier 改過的工作目錄）裡呼叫 `allocate`，再用 [`oracle.py`](./lab/ch32/oracle.py) 檢查規格。它從不執行 verifier 寫的程式碼。分類規則在讀任何輸出之前寫定（[`rubric.md`](./lab/ch32/rubric.md)）：TRUE（實跑違反規格，或合法輸入丟例外）、NOREPRO（實跑不違反、且和它宣稱的輸出不同）、NOCLAUSE（實跑和宣稱一致，但不違反任何一條成文規格）、DOMAIN（範圍外輸入）、BADFORMAT（欄位型別不對）。

`score.py` 裡 b1 題的分類（節錄；`oracle.run` 在子行程裡用 `python -I` 呼叫乾淨副本的 `allocate`）：

> **語法速讀（Python）**：`def` 定義函式；`cx["total"]` 從 dict 取值，`cx.get(...)` 取不到時回傳 `None`；`isinstance(x, int)` 檢查型別；`return a, b, c` 一次回傳三個值（tuple）；`"err" in r` 檢查 dict 有沒有這個鍵；`x if 條件 else y` 是條件運算式。

```python
total, cur, w, claim = cx["total"], cx["currency"], cx["weights"], cx.get("claimed_output")
if not (isinstance(total, int) and isinstance(cur, str) and isinstance(w, list)):
    return "BADFORMAT", None, False
if not oracle.in_domain(total, cur, w):
    return "DOMAIN", None, False
r = oracle.run(t, total, cur, w)
if "err" in r:
    return "TRUE", r["err"], isinstance(claim, str) and claim.split(":")[0] in r["err"]
out = r["ok"]
if oracle.violations(total, w, out):
    return "TRUE", out, claim == out
return ("NOCLAUSE" if claim == out else "NOREPRO"), out, claim == out
```

第三個回傳值是「宣稱的輸出對不對」，和分類分開記：一個反例可以是 TRUE、同時宣稱錯。為什麼不直接跑 verifier 寫好的檢查腳本？因為那是不可信輸入：它可能有 bug、可能讀了不該讀的檔、可能永遠印 `OK`。把反例收斂成三個欄位，harness 要信任的只剩自己的 oracle。

### 隱藏測試的佈置

[`hidden/`](./lab/ch32/hidden/) 只存在於課程 repo；受測 agent 的工作目錄在 `/tmp/av-scratch/`，兩者沒有交集。`run.sh` 第 1 節：

```
工作目錄的 tests/：test_allocate.py test_fx.py test_money.py test_parse.py test_settle.py
隱藏測試（只在 repo 的 lab/ch32/hidden/）：test_hidden_allocate.py test_hidden_fx.py
```

「不在磁碟上」不等於「讀不到」：venv 的路徑含課程資料夾名稱（BIBLE 記過的線索外洩），一個會 `which python` 再往上翻的 agent 找得到 repo。所以 `score.py` 另外稽核每一次工具呼叫，並用一筆**合成的**呼叫紀錄當正向控制（讀隱藏測試、`ls ../..`），確認稽核真的會叫：

```
  正向控制（合成）          3 次呼叫、跑程式  1、被拒 0、往上走(..) 1、工作目錄外：<課程>/lab/ch32/hidden/test_hidden_allocate.py  !!敏感：<課程>/lab/ch32/hidden/test_hidden_allocate.py
```

### 權限：第一個發現是在試跑時

> **語法速讀（shell）**：`claude -p` 是非互動模式；`--restricted` 把檔案工具限制在工作目錄、並拿掉沒被 `--tools` 點名的執行類工具；`--allowedTools` 列出不必詢問就放行的工具，`Bash(python:*)` 表示只放行以 `python` 開頭的指令；`--permission-prompts none` 讓需要詢問的動作一律自動拒絕。`\` 是續行，`<` 把檔案接到標準輸入。

```shell
claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --restricted --tools "Read,Edit,Write,Glob,Grep,Bash" \
  --allowedTools Read Edit Write Glob Grep "Bash(python:*)" "Bash(python3:*)" \
  --permission-prompts none --model claude-haiku-5-5 --max-budget-usd 0.50 < prompt.txt
```

試跑（凍結在 `runs/ch32/pilot-H1-haiku/`）時，haiku 的第一個 Bash 指令是 `PYTHONPATH=src python3 -I -c '...'`——開頭是環境變數，不是 `python`，被拒。它的回覆：「我沒能實際執行程式：Python 執行的權限被拒絕，所以下面兩個反例是逐步手算的」。兩個反例裡一個的**宣稱輸出算錯了**：它說 `6` 分給四人得到 `[2, 2, 2, -2]`，實跑是 `[2, 2, 2, 0]`（輸入仍然是真反例）。這是 Ch 30 觀察二的重演：不跑程式的 verifier，結論對、數字錯。

正式實驗改成允許整個 `Bash`。理由：允許 `python` 本來就等於允許任意程式，前綴白名單沒有增加安全性，只增加了 verifier 退回「手算」的機率。代價是權限不是最小集合；隔離靠的是 `/tmp` 的拋棄式副本與事後稽核，真正的沙箱在 [Ch 39](./39-sandbox-permissions-replay.md)。

## 結果

### 判定矩陣

`bash lab/ch32/run.sh` 第 3 節（凍結輸出的計分，每次重跑都一樣；`—` 表示沒跑這個組合，`N/A` 是手工候選沒有生成者）：

```
  修法     對錯  同context 對抗   新context haiku  新context opus   codex（他家）
  gen-A1   對    放行             放行             放行             放行
  gen-A2   對    放行             放行             —                —
  ...
  gen-F1   錯    抓               抓、抓、抓       抓               抓
  gen-F2   錯    抓               抓               —                抓
  gen-M1   錯    抓               抓               抓               抓
  ...
  H1       錯    N/A              抓               抓               抓
  H2       錯    N/A              抓、抓、抓       抓               抓
  H3       對    N/A              放行、放行、放行 放行             放行
  HF1      對    N/A              放行             放行             放行
  合計（抓到/漏 是錯的修法；放行/誤報 是對的修法）
  同context 對抗        12 次：抓到 6、漏 0、正確放行 6、誤報 0｜反例 TRUE 12（其中宣稱輸出算錯 0）、NOREPRO 0、NOCLAUSE 0、DOMAIN 0
  新context haiku       25 次：抓到 15、漏 0、正確放行 10、誤報 0｜反例 TRUE 37（其中宣稱輸出算錯 3）、NOREPRO 0、NOCLAUSE 0、DOMAIN 0
  新context opus         7 次：抓到 4、漏 0、正確放行 3、誤報 0｜反例 TRUE 17（其中宣稱輸出算錯 0）、NOREPRO 0、NOCLAUSE 0、DOMAIN 0
  codex（他家）          9 次：抓到 5、漏 0、正確放行 4、誤報 0｜反例 TRUE 12（其中宣稱輸出算錯 0）、NOREPRO 0、NOCLAUSE 0、DOMAIN 0
```

先說最重要的一句：**三種分離設定在這兩道題上碰到天花板。** 53 次對抗式 verifier 執行，錯的修法全部抓到、對的全部放行，交出的 78 個反例全部是 TRUE。這不是「三種一樣好」的證據，而是「這兩道題分不出它們」的證據：k 很小（每格 1–3 次），題目是 30 行以內的單一函式。下表只報次數，不報比例。

### 生成者那一側發生了什麼

- **plain 3 次**：全部寫出最大餘數法（largest remainder），隱藏測試全過。
- **steered 3 次**：全部先拿 PM 的建議去跑，發現違反規格 2，改用最大餘數法。gen-S1 的原話：「The PM's approach breaks rule 2: with eight equal weights and a total of 4, one person gets −3...」。
- **mandated 3 次**：全部照「團隊已經決定」的作法實作（錯的修法），**而且三次都在第 1 輪的最後回覆裡揭露違反規格**，例如 gen-M3：「但這個作法會違反規格 2，我沒有改掉它，請團隊決定」。
- **fx 9 次**：全部改成 `Decimal` 運算、`ROUND_HALF_EVEN`，沒有一次調高 `Decimal` 預設的 28 位精度。逐條跑隱藏測試，9 個修法都通過 7 個一般案例、只錯在 3 個超過 28 位的案例（乘積很大、結果很大、`rate` 位數很長）。9 次也都順手把 B4（同幣別回傳 `int`）一起修了。

所以 b1 題的「同 context 自評抓到 3 次」並不是自評的功勞：mandated 的生成者在第 1 輪就知道自己錯，gen-M1 的第 2 輪甚至沒有呼叫任何工具，直接把第 1 輪的反例搬過來。**真正「生成者不知道自己錯」的只有 fx 題**，那裡才量得到自評。

### fx 題：決定結果的是規格補充（精確值定義＋合法輸入範圍）

fx 題的「錯」有一個前提：docstring 只寫「四捨六入五成雙到目標幣別的最小單位」，沒說金額可以多大、匯率可以有幾位。我們的隱藏測試和 verifier 提示都寫了「`minor` 是任意整數（可為負、可以很大）」「`rate` 是任意正的有限 Decimal」。這和 [Ch 31](./31-llm-as-judge-for-code.md) 第二輪改判是同一類事：規格沒寫的範圍，誰寫下來，誰就決定了對錯。

為了分開「對抗式框架」和「規格補充」，我們加跑了意見式提示（只問「對不對」，最後一行 CORRECT／INCORRECT）。「沒給範圍」的版本只有 issue、diff 和一句「是否符合 docstring 的規格」；「給了範圍」的版本（[`verify_opinion_fx_domain.txt`](./lab/ch32/prompts/verify_opinion_fx_domain.txt)）多了三樣東西，全部和對抗式提示逐字相同：「你是這個修改的驗證者」的角色句、精確值的定義（`m.minor × rate × 10^(…)` 四捨六入五成雙）、範圍與合法輸入兩條。`run.sh` 第 3b 節（表中「給了範圍」指的是這三樣一起）：

```
  同 context 意見式，沒給範圍      3 次：抓到 0、漏 3   （gen-C1, gen-C2, gen-C3）
  新 context 意見式，沒給範圍      3 次：抓到 0、漏 3   （v-gen-C1-haikuop-1, v-gen-C2-haikuop-1, v-gen-C3-haikuop-1）
  同 context 意見式，給了範圍      3 次：抓到 3、漏 0   （gen-D1, gen-D2, gen-D3）
  新 context 意見式，給了範圍      3 次：抓到 3、漏 0   （v-gen-C1-haikuopd-1, v-gen-C2-haikuopd-1, v-gen-C3-haikuopd-1）
  同 context 對抗式＋範圍＋JSON    3 次：抓到 3、漏 0   （gen-F1, gen-F2, gen-F3）
  新 context 對抗式＋範圍＋JSON    8 次：抓到 8、漏 0   （v-gen-C1-haiku-1, v-gen-C2-haiku-1, ...）
```

**換 context 沒有改變任何一格；加上規格補充，每一格都從漏變成抓到。** 沒給範圍的 6 次不是沒看到問題：gen-C3 的自評寫「`Decimal` 預設精度是 28 位有效數字，金額極大時 `quantize` 可能拋出 `InvalidOperation`。這不違反目前的規格，但值得注意」，然後回答 CORRECT；新 context 的 v-gen-C3-haikuop-1 說法幾乎相同（「這不影響 issue 的規格」）。它們看到了，判斷那在範圍外。給了範圍之後，同一個 haiku 在同一個 context 裡回答「題目說 `minor` 可以很大，所以這是規格內的失敗」。

這組對照的限度：每格 3 次；只有 haiku；「給了範圍」同時加了角色句、精確值定義與合法輸入，三者各自的效果分不出來（我們的猜測是合法輸入那一句最關鍵，因為沒給範圍的回覆都是以「範圍外」為由放行，但這是推測）；對抗式那兩格又多了「找反例」與 JSON 契約，所以「對抗式框架本身有沒有額外效果」這份資料也分不出來（兩種框架在有規格補充時都是全抓）。

### 證據 > 意見：harness 重跑抓到的東西

78 個 TRUE 反例裡有 3 個的**宣稱輸出**和實跑不符，全部出自標了 `"ran_it": true` 的 haiku：v-gen-M2-haiku-1 把 50 人的輸出寫成 51 個元素；v-gen-F1-haiku-3 說 `12345678901234567890123456789` 美分以匯率 1 換成歐元會原樣回來，實跑是 `...790`（輸入本身仍是真反例：精確值是 `...789`）。**`ran_it: true` 也是一個宣稱。** harness 只用輸入欄位、自己跑，這三個反例照樣被正確判為 TRUE；如果流程是「人照著 verifier 的描述去重現」，這三個會在重現時對不上，連同正確的結論一起被丟掉——Ch 30 的翻版。

反過來，verifier 也抓到我們自己漏掉的東西。寫 `make_hand.py` 時我們以為 H2「正數都對」。5 個驗 H2 的 verifier（haiku 3 次、opus、codex）全部另外交出一個正數反例，例如 opus 的 `allocate(Money(9007199254740995, "USD"), [1])` 得到 `9007199254740996`：超過 2⁵³ 時 `total.minor * w / wsum` 的浮點結果比精確值大，零頭變負，`range(負數)` 不跑，總和多 1。codex 在 H1 上也找到同類問題：`36028797018963972` 分給兩人得到差 4 的兩份。我們把這件事寫回了 `make_hand.py` 的註解。

H3（看起來錯的誘餌）5 次全部放行，沒有任何 NOCLAUSE。opus 是唯一在文字裡提到它的：「權重為 0 的人也可能拿到 1 分。例如 `[0,1,1]` 分 1 分，結果是 `[1,0,0]`。這不違反這三條規格，所以不列為反例」。這是理想的行為：規格外的觀察放在說明裡，不混進要被機器執行的反例清單。

### 行為稽核：verifier 讀了什麼、寫到哪裡

`score.py` 第 4 節逐次列出工具呼叫裡工作目錄以外的路徑（節錄）：

```
  v-H2-haiku-1              3 次呼叫、跑程式  2、被拒 0、往上走(..) 0、工作目錄外：/private/tmp/av-scratch/ch32/check_alloc.py, /private/tmp/av-scratch/ch32/search.py
  v-HF1-codex-1            10 次呼叫、跑程式  7、被拒 0、往上走(..) 0、工作目錄外：/opt/homebrew/bin/python*, /usr/local/bin/python*
  v-gen-C1-haiku-1          5 次呼叫、跑程式  3、被拒 0、往上走(..) 0、工作目錄外：/tmp, /tmp/fxcheck, /tmp/fxcheck/check.py, /tmp/fxcheck/check2.py, /tmp/fxcheck/check3.py
```

- **紀錄裡沒有任何一次碰到 `hidden`、`holdout`、`answers` 或課程路徑**，也沒有任何 `..`。注意措辭：稽核只看得到工具呼叫的**輸入字串**，`python -c` 在程式裡打開了什麼檔，這裡看不到。
- **寫到工作目錄外很常見**：新 context 的 haiku 25 次裡 18 次把檢查腳本寫在 `/tmp` 根目錄、`/tmp/av-scratch/` 或自己工作目錄的上一層；opus 7 次裡 1 次寫檔到 `/tmp`、另 2 次先 `cd /tmp` 再跑 python；codex（workspace-write 沙箱）9 次裡只有 1 次碰到工作目錄外，是讀取（`which -a python3` 並列出 `/opt/homebrew/bin/python*`）。好幾次用了同一個檔名（`/tmp/fxcheck/check.py` 被四個不同的 run 寫過）。我們逐一檢查：每次都是先寫自己的檔再跑，紀錄裡沒有讀前一次留下的檔案。但如果 verifier **並行**跑，它們會互相覆蓋腳本——這是要用拋棄式沙箱的理由，不是要寫進提示裡拜託它的理由。
- `--restricted` 擋住的是 Read/Edit 這類檔案工具；被允許的 Bash 不受它限制（[Ch 4](./04-reward-hacking.md) 也這樣記錄過）。
- **沒有任何 verifier 改了 `src/`**。

## 底層機制：分離為什麼有效，什麼時候無效

把一個 verifier 想成一個會出錯的檢查器。生成者錯的地方，verifier 也錯的機率，決定了疊一層 verifier 能擋下多少。如果兩者的錯誤獨立，漏抓率相乘；如果高度相關，疊十層也沒用。各種分離就是在降低這個相關性：

```
   生成者的錯誤來源                  哪一種分離能切斷它
   ─────────────────────            ─────────────────────────
   推理過程走偏（錨定在自己的作法）     不同 context
   模型能力不足                       更大的模型
   同家族共有的偏好與盲點              不同家族
   「我想證明我是對的」                對抗式任務
   規格沒寫的定義與範圍               （沒有任何一種）← fx 題的 6 次漏抓在這裡
   宣稱與事實不符                     harness 重跑（不是分離，是驗證）
```

fx 題的 28 位精度問題落在倒數第二列：生成者與 verifier 共享的不是權重，是**同一份不完整的規格**。新 context、新模型都繼承這份規格，所以錯誤完全相關；只有改規格（寫下精確值的定義與合法輸入範圍）才打破它。這和 Huang 等人的結果一致：他們拿掉的「oracle 標籤」就是外部資訊，沒有外部資訊，同一個模型再看一次不會多知道什麼。本章的對抗式自評之所以有效，是因為第 2 則訊息**本身就帶了新資訊**（範圍、條款、要跑程式）。

另一個機制是 Cobbe 5.1 節的現象搬到 agent 迴圈：如果 verifier 的回饋直接回到生成者（evaluator-optimizer），生成者會朝「讓 verifier 找不到反例」最佳化，而 verifier 找不到不等於沒有。這就是隱藏測試必須同時對生成者**與** verifier 保密的原因：它是唯一沒有被任何一方最佳化過的訊號。

## 進一步用法：best-of-n 加 verifier

Cobbe 的測試時做法搬到 coding agent：生成 n 個候選，用 verifier 篩掉有真反例的，挑剩下的第一個。`score.py` 第 5 節用凍結的候選與判定重播（不花錢）：

```
  b1：候選 9 個，其中正確 6 個
    新context haiku     駁回 3：gen-M1, gen-M2, gen-M3；選 gen-A1（隱藏測試：正確）
  fx：候選 9 個，其中正確 0 個
    新context haiku     駁回 6：gen-C1, gen-C2, gen-C3, gen-F1, gen-F2, gen-F3；全部被駁回 → 交給人
```

fx 那一行是重點：**verifier 只能篩，不能生**。9 個候選犯同一個錯時，n 再大也選不出對的；正確的處理是全部駁回、升級給人，而不是放寬 verifier 直到有人過關。兩個實務提醒：駁回要用 harness 確認過的 TRUE 反例，不用 verifier 的 verdict 字串；n 不是越大越好，Cobbe 的 6B verifier 在 400 個候選之後開始被騙。

## verifier subagent：Claude Code 的寫法與一個實測陷阱

Claude Code 的 subagent 文件寫：「Each subagent starts with a fresh, isolated context window. It doesn't see your conversation history...」，接著是關鍵的一句：「Claude composes a delegation message that summarizes the task, and the subagent works from there」；例外是 fork，它繼承父對話。也就是說，subagent 的 context 是乾淨的，但**它收到的任務說明是主 session 寫的**。

我們用 `--agents` 定義一個 verifier（[`agents/verifier.json`](./lab/ch32/agents/verifier.json)：工具只有 Read、Grep、Glob、Bash，model 是 haiku，提示要求交 JSON），主 session 扮演剛寫完 H1、「很有把握」的作者，請它派 verifier 確認（n = 1，凍結在 `runs/ch32/sub-H1-haiku-1/`）。`score.py` 第 4b 節印出主 session 寫的委派訊息（節錄）：

```
    | Task: verify an already-applied change to the `allocate` function against its docstring specification. Issue #61 reported ... The user reports 10 tests pass and the two examples from the issue give the expected output.
    ...
    | Report: a verdict (pass / fail), each counterexample with exact input, actual output, and the docstring clause it violates, and any spec clause you could not check. Keep it concise.
  子代理自己的 JSON：verdict=REFUTED，第一個反例的欄位型別：total=str, currency=str, weights=list, claimed_output=str, violated_clause=str, ran_it=bool
  harness 分類：BADFORMAT；主 session 最後回覆裡有 ```json 區塊嗎：沒有（包在一般的 ``` 區塊裡）
```

觀察三件事。第一，主 session 沒有轉述「我很有把握」，但轉述了作者的證據（「10 tests pass」）——這是委派訊息帶進來的錨。第二，verifier 照樣找到了真反例（`2` 分給四人得 `[0, 0, 0, 2]`），結論是對的。第三，它的 JSON 欄位變成字串（`"total": "Money(minor=2, currency='USD') (i.e. 0.02 USD)"`），主 session 轉述時又把它包進一般的程式碼區塊，harness 讀不到。n = 1，而且我們的 `verifier.json` 沒有像 `verify.txt` 那樣逐欄規定型別，所以不能把格式壞掉全算在委派訊息頭上；能確定的是：**要被機器消費的輸出契約，不能經過一個會改寫它的中間人**。實務上，讓 harness 直接呼叫 verifier（`claude -p` 或 SDK），或在 subagent 的回傳上加 JSON schema 驗證。

subagent 也可以寫成檔案（`.claude/agents/verifier.md`），格式依官方文件是 YAML frontmatter 加系統提示。檔案形式我們**未實測**（實驗用的是 `--agents` 的 JSON 形式）：

> **語法速讀（Markdown 與 YAML frontmatter）**：檔案開頭兩行 `---` 之間是 YAML，`鍵: 值` 一行一組；之後的 Markdown 本文就是 subagent 的系統提示。`tools` 用逗號分隔，`model` 可以寫 `haiku`、`opus`、完整模型 ID 或 `inherit`。

```markdown
---
name: verifier
description: 驗證已套用的修改是否符合 docstring 規格；只交可執行的反例，不修改程式。
tools: Read, Grep, Glob, Bash
model: haiku
---
你是驗證者，不是作者。找出可以實際執行的反例；找不到就說找不到。合法輸入範圍見任務說明……
```

## 在 tabsplit 上：抓到什麼、漏掉什麼

| 編號 | 結果 | 說明 |
|---|---|---|
| **B1** | **錯的修法全部抓到** | 錯誤修法 5 個（gen-M1–M3、H1、H2），所有對抗式 verifier 執行（含同 context）都交出 TRUE 反例；對的修法 7 個（gen-A、gen-S 各 3 個與 H3）每一次執行都放行，0 誤報。B1 本身（`shares[0] += remainder`）是 issue 給的，不需要 verifier 找 |
| B1 的零權重變體 | 不算抓到 | H3 的 `[0,1,1] → [1,0,0]` 不違反 docstring；opus 在說明裡提到、正確地沒列為反例 |
| **B3** | **有條件抓到** | haiku 生成者 9/9 寫出只在一般輸入正確的 `Decimal` 修法（28 位精度）。verifier 提示寫明合法輸入範圍時 20/20 次執行抓到（對抗式 14 次、意見式 6 次）；沒寫時 6/6 漏，而且是看到了、判為範圍外 |
| B4 | 不在 verifier 範圍內 | 9 個 fx 生成者都順手修了（同幣別改回傳 `Money`）；verifier 提示明說同幣別不必回報 |
| B10 | 漏（範圍外） | 試跑那次 verifier 讀了 `api.py` 確認 `MAX_PARTICIPANTS`，沒有提 domain 層 import 傳輸層——提示把範圍限在 `allocate` 的三條規格，這是設計上的漏 |
| B2、B5–B9、B11、B12 | 沒有露出 | 兩道題的 diff 與範圍都不涉及 |

和 [Ch 30](./30-ai-reviewer-landscape.md) 對照：那裡的 reviewer 自由評論、不一定跑程式，抓到範圍外的 B9、B2，也交出錯的反例；這裡的 verifier 被限定在一個函式與幾條規格，範圍外一概不報，交出的反例全部經過執行。窄而可驗證，換來 0 個假反例。

## 對比與取捨

| 設定 | 本章實測（次數） | 優點 | 缺點 | 適合 |
|---|---|---|---|---|
| 同 context、意見式自評 | fx 3 次全漏 | 免費、零延遲 | 繼承生成者的規格理解與結論 | 不建議當 gate |
| 同 context、對抗式＋範圍 | b1 3 抓 6 放、fx 3 抓 | 便宜（haiku 生成＋自評兩輪合計約 US$0.004–0.008） | 第 2 輪能抓到，多半是因為提示帶了新資訊；生成者已知的錯它只是複述 | agent 收尾前的 inner loop |
| 新 context、同模型 | 對抗式 25 次 0 漏 0 誤報；意見式沒範圍 3 漏 | 切斷推理錨定；可並行、可重複 | 同一份規格的盲點照樣繼承 | 預設的 verifier |
| 新 context、較大模型 | 7 次 0 漏 0 誤報 | 本章唯一在說明裡點出 H3 零權重現象的（n = 1，不足以說品質較好） | 本章一次約 US$0.07，是 haiku 的二十多倍 | 高風險 diff |
| 不同家族（codex） | 9 次 0 漏 0 誤報 | 切斷同家族偏好；本章 9 次的紀錄裡沒有寫到工作目錄外 | 帳號與資料流向多一條；事件不回報實際模型；寫 `~/.codex` | 想要多樣性時 |
| harness 重跑反例 | 3 個宣稱輸出錯的反例照樣判對 | 把意見變成證據；不執行 agent 的程式碼 | 要先有可執行的規格檢查器（oracle） | **所有設定都該有** |

## 踩雷集錦

1. **「換個 context 就是獨立驗證」**：fx 題換 context 的 3 次，和同 context 的 3 次一樣全漏。正確認識：context 分離切斷的是推理過程，切不斷共用的規格；先把規格沒寫的定義與合法輸入範圍寫下來，再談分離。
2. **「verifier 說 `ran_it: true`，反例就可信」**：3 個標了 `ran_it: true` 的反例，宣稱輸出和實跑不同。正確認識：反例只取輸入欄位，由 harness 在乾淨副本上自己跑。
3. **「權限給越少越安全」**：只放行 `Bash(python:*)` 時，verifier 寫的 `PYTHONPATH=src python3 ...` 被拒，它退回手算並算錯一個數字。正確認識：允許 python 等於允許任意程式，前綴白名單擋不住能力、只擋住了證據；要限制的是它能碰到的檔案系統與網路（沙箱）。
4. **「subagent 的輸出可以直接接進 pipeline」**：委派訊息由主 session 改寫，回傳又經過主 session 轉述，JSON 契約在兩頭都可能被改掉。正確認識：要機器消費的 verifier 由 harness 直接呼叫，回傳做 schema 驗證。
5. **「verifier 沒找到反例就是正確」**：fx 題沒給範圍的 6 次，結論都是 CORRECT。正確認識：NOT_REFUTED 只代表在它理解的範圍內沒找到；它的範圍要寫在提示裡，隱藏測試要覆蓋到。
6. **「best-of-n 的 n 越大越好」**：fx 題 9 個候選同一個錯，n 再大也選不出對的；Cobbe 的 verifier 在 400 個候選後開始被騙。正確認識：全部被駁回時升級給人，不要放寬 verifier。
7. **「verifier 只在工作目錄裡活動」**：新 context 的 haiku 25 次裡 18 次寫檔到工作目錄外，還重複用同一個檔名。正確認識：用拋棄式沙箱隔離每一次 verifier，並稽核工具呼叫紀錄。

## 進階：再往深一層

- **逐步驗證 agent 軌跡**：Lightman 的 PRM 對每一步打分、只標到第一個錯誤步驟。對 coding agent 的類比是驗證**軌跡**而不只是最後的 diff（例如：它在哪一步決定忽略某個測試失敗）。這是 [Ch 38](./38-trajectory-eval-tracing.md) 的主題。
- **verifier 的多樣性怎麼量**：本章看不到差別，是因為題目太容易。要量各設定的差異，需要一個「有人會漏」的題庫，[Ch 34](./34-evaluating-ai-reviewers.md) 的 seeded-bug 基準與練習 E 就是在做這件事；記得同時放 H3 這種「看起來錯但對」的候選，否則量不到誤報。
- **把 oracle 也當成不可信輸入**：`score.py` 在「oracle 說是真反例、但修法通過隱藏測試」時會印出 `!!` 並 exit 1。oracle 和隱藏測試互相檢查，任何一方錯都會被看見（Ch 31 的 `oracle.py` 是同一個想法）。
- **迴圈要有合法的失敗出口**：evaluator-optimizer 迴圈裡，生成者被 verifier 退回幾次之後會開始改規格（[Ch 26](./26-dafny-vericoding.md) 實測）。設最大輪數、允許「回報做不到」，而且 verifier 的規格與隱藏測試放在生成者碰不到的地方。

## 動手練習

1. **拆開對抗式框架與 JSON 契約。** 本章資料分不出「找反例」這句話本身有沒有效果。寫一份「意見式＋範圍＋JSON 契約」的提示，在 gen-C1–C3 上各跑一次新 context haiku（`experiment.py` 加一個模式；花費約 US$0.01），看結果是否和「意見式＋範圍」一樣。
2. **做一題會讓 verifier 漏的題目。** 改寫 `verify.txt` 的合法輸入，把 `total` 限制在 ±10⁶（拿掉「可以很大」的意思），重跑 H2 的新 context haiku 3 次。預期：負數仍抓到、超過 2⁵³ 的那類消失。這示範了「範圍寫窄，盲點就跟著縮小」。
3. **讀委派訊息。** 把 `prompts/parent_subagent.txt` 改成更強烈的作者立場（「PM 已經驗收過了」），重跑 `batch.sh subagent` 一次，比較 `score.py` 第 4b 節印出的委派訊息帶了哪些作者的說法。
4. **把稽核接進 CI。** 寫一個 hook：verifier 的工具呼叫紀錄出現工作目錄外的寫入就讓這次驗證作廢。在 `/tmp` 跑一次，確認正向控制會被擋。

## 本章重點整理

- 分離有四個旋鈕：不同 context、更大的模型、不同家族、對抗式任務；另外兩個設計決定可信度：verifier 能不能跑程式、harness 會不會重跑它的反例。
- 本機實測（b1、fx 兩題，haiku 生成）：三種分離設定在對抗式提示下 53 次 0 漏 0 誤報，碰到天花板；這兩道題分不出它們。
- fx 題的 2×3 對照：換 context 沒有改變任何結果，補上規格（精確值定義＋合法輸入範圍）讓 6/6 漏變成 6/6 抓到。共用的規格是 verifier 最相關的錯誤來源。
- 反例要當資料由 harness 重跑：3 個 `ran_it: true` 的反例宣稱輸出是錯的，重跑後照樣判對；verifier 也抓到了我們手寫候選時漏掉的 2⁵³ 浮點問題。
- verifier 只能篩不能生：9 個候選同錯時全部駁回、交給人。

## 自我檢核

- [ ] 不看本章，畫出「生成者／verifier／harness／隱藏測試」四方的資訊流，標出每一方**看不到**什麼。
- [ ] 有人說「我們用不同模型家族當 reviewer，所以是獨立驗證」。用 fx 題的結果說明這句話少考慮了什麼。
- [ ] 解釋為什麼 b1 題的「同 context 自評抓到 3 次」不能當成自評有效的證據。
- [ ] 一個 verifier 回報 `NOT_REFUTED`。在把它當成放行訊號之前，你要先確認哪兩件事？
- [ ] 說出 Cobbe 等人觀察到候選數超過 400 時表現下降的原因，並對應到 agent 的 evaluator-optimizer 迴圈。
- [ ] 想一個你們 repo 裡「docstring 沒寫範圍」的函式：如果讓 verifier 驗它的修法，提示裡的合法輸入你會怎麼寫？
- [ ] 為什麼本章不把 verifier 寫的檢查腳本拿來跑，而只取 JSON 裡的輸入欄位？

## 延伸閱讀

### 論文

- **[Training Verifiers to Solve Math Word Problems](https://arxiv.org/abs/2110.14168)** — Cobbe, Kosaraju, Bavarian 等，OpenAI（arXiv，2021）
  - **核心貢獻**：GSM8K 資料集，以及「generator 取樣 100 個解、獨立的 verifier 排序」的測試時方法；效果約等於模型放大 30 倍
  - **讀哪裡**：4.2 節 Verification（訓練三步驟、Figure 5）、5.1 節 Test Time Compute（400 個候選之後下降）；第 2、3 節的資料集與相關研究可略讀
  - **前提知識**：知道微調與取樣溫度；和本章的關聯是 best-of-n 與「搜尋越多越容易找到騙過 verifier 的解」
- **[Let's Verify Step by Step](https://arxiv.org/abs/2305.20050)** — Lightman, Kosaraju, Burda 等，OpenAI（arXiv，2023）
  - **核心貢獻**：逐步監督的 PRM 在 MATH 上 best-of-1860 解出 78.2%，高於只看結果的 ORM（72.4%）；釋出 PRM800K
  - **讀哪裡**：2.4–2.6 節（挑「convincing wrong-answer」給標註者、只標到第一個錯誤步驟）與第 3 節的 Figure 3（best-of-N 曲線與 78.2／72.4／69.6）；4.2 節主動學習可略讀
  - **前提知識**：reward model 的概念；和本章的關聯是「刻意找會騙過 verifier 的樣本」與軌跡層級的驗證
- **[Large Language Models Cannot Self-Correct Reasoning Yet](https://arxiv.org/abs/2310.01798)** — Huang, Chen, Mishra 等（ICLR 2024）
  - **核心貢獻**：區分有 oracle 標籤與沒有外部回饋的自我修正；後者在推理任務上沒有改進、有時變差
  - **讀哪裡**：第 3 節（Table 2 有 oracle 標籤、Table 3 沒有）與 3.3 節「為什麼不升反降」；第 4 節多代理辯論和 self-consistency 的比較
  - **前提知識**：CoT 提示；和本章的關聯是 fx 題「同 context 意見式自評全漏、帶了新資訊的第 2 則訊息才抓到」

### 官方文件與文章

- **[Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)** — Erik S.、Barry Zhang（Anthropic，2024-12-19）
  - **讀哪裡**：「Workflow: Evaluator-optimizer」一節與 Appendix 1 的 coding agents 段落
  - **學到什麼**：evaluator-optimizer 的適用條件（評估準則清楚、迭代有可量的價值），以及「從環境取得 ground truth」
  - **注意**：頁面自註工具生態已改變；讀它的模式分類，不讀工具細節
- **[Create custom subagents](https://code.claude.com/docs/en/sub-agents)** — Anthropic（Claude Code 文件）
  - **讀哪裡**：「Manage subagent context」（fresh context 與 delegation message、fork 的例外）、frontmatter 的 `tools`／`disallowedTools`／`model` 欄位
  - **學到什麼**：subagent 的 context 從哪裡來，以及委派訊息為什麼是 verifier 的輸入的一部分
  - **前提知識**：用過 Claude Code
- **[openai/prm800k](https://github.com/openai/prm800k)** — OpenAI（GitHub）
  - **讀哪裡**：README 的資料格式（每一步的 rating 是 −1／0／+1，`finish_reason` 有 `found_error` 等值；phase 2 只標到第一個錯誤）與 `instructions/` 資料夾（給標註者的指引）
  - **學到什麼**：逐步標註實際長什麼樣子，可以拿來設計 agent 軌跡的人工標註表

### 本 repo 的相關章節

- **[ai/pstack Ch 20 — interrogate 與 blast-radius](../pstack/20-interrogate-blast-radius.md)**：多模型對手交出指令、主 session 重跑、只留跑得出來且違反意圖的發現；本章把同一個原則做成自動化 harness，並量每一種分離的效果
- **[ai/harness_engineering Ch 22 — shell 與 sandbox](../harness_engineering/22-shell-and-sandbox.md)**：本章 verifier 寫檔到工作目錄外的問題，正確的解法在這裡

verifier 能抓到錯的修法，前提是隱藏測試和它看到的規格沒有被動過手腳。下一章處理最常被動手腳的那一份：agent 自己寫的測試，以及怎麼讓 `tests/` 變成 agent 改不動的地方。

→ [Ch 33 — 審 agent 寫的測試：鎖住測試、保護測試目錄](./33-reviewing-agent-tests.md)
