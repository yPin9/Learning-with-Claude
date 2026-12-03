# Ch 12 — 洞察卡與問題陳述

> **目標**：把定案的主題表往前推兩步。第一步寫**洞察卡**（insight card，INS）：每張卡把觀察和推論分開寫，附支持的 FB 編號、逐字原句、則數、基準數字、反例與信心，只有一則支持的降為「待驗證假設」。第二步從洞察卡挑問題，寫成六欄的**問題陳述**（problem statement，PRB），每一欄指得出依據，並把業務那句「客戶說要加 AI」改寫成問題句。你也會看到一個回饋和事件資料互相矛盾的真實例子（FB-06、FB-28 要的報到與釋放，資料裡早就有），以及第一次呼叫 Claude 時寫檔被拒的紀錄。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0。本章**沒有新的模型呼叫**；Claude 的草稿來自三個凍結 run：`runs/ch12_insights_attempt1`（寫檔被拒的第一次）、`runs/ch12_insights`（洞察卡草稿）、`runs/ch12_problem`（問題陳述草稿），都是 2026-12-03、配方 P、`claude-opus-5-5`、Claude Code 2.1.333、各一次呼叫。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。回饋與 `data/events.db` 全部是**合成**資料；審查草稿、決定定案內容的是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

## 為什麼需要這個？

[Ch 11](./11-feasibility-value.md) 判了「有條件 go」：一句話訂會議室做得出來、值得做，前提是後端擋得下錯的提案。下週要開方案討論會（[Ch 13](./13-three-solutions.md)），主管先丟來兩個問題：

- 「我們到底在解決什麼問題？主題表列了六個，方案要對著哪一個比？」
- 「業務轉來客戶丙那封，說競品都有 AI 了、明年沒有就換掉（FB-23）。這不就是問題嗎？」

[themes.md](./lab/artifacts/themes.md) 答不了。主題表回答「很多人提到什麼」：TH-04 幽靈預約 5 則，支持清單和原句都核對過。它不回答「為什麼會這樣」，也不回答「先解哪一個」。方案討論會需要的是一句話：誰、在什麼情境、想完成什麼、被什麼擋住、現在怎麼繞、代價多大。少了這句，三個方案會各自對著自己想像的問題打分。業務那句則是另一種危險：它聽起來很急、很具體，但它是解法，不是問題。直接拿它當方向，做完也無從判斷解決了什麼。

這一章交出三份檔案：[insights.md](./lab/artifacts/insights.md)（INS-01～INS-08）、[problem-statement.md](./lab/artifacts/problem-statement.md)（PRB-01 先處理、PRB-02 另案，外加 FB-23 的改寫），以及記錄人改了什麼的 [insights-review.md](./lab/artifacts/insights-review.md)。

## 先建立直覺：飛安事故調查報告的事實與分析

翻開一份飛安事故的調查報告，你會看到調查員把東西寫在不同的段落裡，而且不混著寫：

```
  飛安事故調查報告                          洞察卡
  ─────────                                 ─────────
  訪談紀錄：機組與目擊者的原話              原句：逐字引用，附 FB 編號
    「進場時沒聽到任何警告」                  「走過去一看根本沒人。」（FB-14）
  事實資料：紀錄器數據，誰重讀都一樣        資料：SQL 算得出，重跑也一樣
    高度、空速、襟翼位置                      MET-10 幽靈預約率 16.9%
  分析：調查員的推論                        推論：我們的解釋
    進場速度過低                              提前訂的人計畫改了，不取消也沒代價
  其他可能因素：逐一列出、逐一檢查          反例或張力
    天氣、機件故障                            FB-06 要的機制，資料說已經有了
  結論：「可能肇因」不寫成「確定肇因」      信心：低／中／高；單則＝待驗證假設
  飛安改善建議                              → 問題陳述、下一步要查什麼
```

分欄的用處是讓下一個讀報告的人分得出哪些是事實、哪些是判斷。訪談紀錄和紀錄器數據換一個調查員來讀也一樣；分析可以被挑戰。機組說「襟翼放下了」，紀錄器卻顯示沒有，調查員不會挑一邊相信，而是兩樣都寫上，再去查是記錯了還是感測器壞了。第五節的 FB-06 就是這種情形。

這個類比在三個地方會失準：

1. **事故調查有辦法逼近確定，產品推論多半沒有**。殘骸可以拆、零件可以送實驗室、模擬機可以把那段航程重飛一次；「提前訂的人計畫改了」沒有一支檢驗能一次證實，只能靠訪談、分租戶的資料、試點慢慢加強。所以洞察卡的信心是「目前證據有多強」，不是「查定了沒」。
2. **一份報告查一起事故，洞察卡面對的是一群人**。受訪的機組就是當事人；一則回饋卻只是 36 家租戶裡某一個人主動寫來的話。回饋的則數不是盛行率，「多少人有這個問題」要用事件資料回答。
3. **調查報告的格式有國際民航組織（ICAO）訂的共同範本，洞察卡的欄位和信心判準是我們自己訂的**。沒有共同標準，所以判準要寫在檔頭，別人才能挑戰你的「高」。

## 橋接：帶編號的引用、信心分級、解法被當成問題

> 這一節的機制在 [AI 應用 Ch 19](../ai_applications/19-rag.md) 的「好格式」、[pstack Ch 7](../pstack/07-investigation-how-why.md) 的「四、五級信心框架（`references/epistemics.md`）」、[ai_bdd Ch 9](../ai_bdd/09-rule-files.md) 的「底層機制：一張候選清單是怎麼算出來的」、[ai_bdd Ch 8](../ai_bdd/08-translation-sandwich.md) 的「一、一個請求的旅程」與 [SDD Final Project](../spec_driven_development/final-project-ship-with-sdd.md) 的「階段 3：撰寫 spec（第 4-5 天）」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**證據來源從文件與 commit 換成使用者回饋與產品事件，觀察和推論分欄、單則降級，回饋和數據矛盾時怎麼寫，以及問題陳述的六欄與依據**。

- AI 應用 Ch 19 的「好格式」用帶 `id` 的 document tag，要求「只用 context、用 [doc1] 標出處、不知道就說不知道」。把 `doc1` 換成 `FB-14`，就是洞察卡原句欄的寫法。
- pstack Ch 7 的五級信心（Direct／Supported／Inferred／Speculative／Unknown）和「用了確定詞就要附引用」。洞察卡的觀察欄要到 Supported 才寫得進去，推論欄最多是 Inferred。
- ai_bdd Ch 9 把信心算成「幾種獨立證據同意」，一律附分子分母。本章的信心判準也數兩種獨立證據：回饋（幾則、幾家租戶）和事件資料（有沒有直接量到）。
- ai_bdd Ch 8 追客戶原信一路被改寫成解法、沒人回頭問。FB-23 是同一種東西的起點：業務轉述的「加 AI」。
- SDD Final 的 spec 範本只用一行說 Problem Statement 要寫「問題是什麼、誰有、現在怎麼解、為何不夠好」。本章把這一行展開成六欄，每欄附依據。

## 一、洞察卡長什麼樣子

主題說「很多人提到什麼」，洞察說「為什麼會這樣、這代表什麼」。先看一張定案的卡，挑最短的 INS-06：

```bash
sed -n '/^### INS-06/,/^- \*\*信心/p' artifacts/insights.md
```

```
### INS-06 固定會議要的是「確定有房」，但最直接的做法（一次訂得很遠）正好落在幽靈預約最多的區段

| 洞察 | 支持 | 則數 | 原句 |
|---|---|---|---|
| INS-06 | FB-15、FB-29 | 2 | 「每週一早上的部門週會，現在只能一週一週訂，很容易忘記，忘了就被別人訂走。」（FB-15）<br>「能不能一次把一整年的都訂起來？現在每個月都要提醒自己去訂。」（FB-29） |

- **觀察**：FB-15（客戶丁）要訂每週週會，FB-29（客戶乙）要訂每月全員大會。兩則都說要靠自己記得去訂，FB-15 說忘了就被別人訂走；FB-29 提出一次訂一整年。事件資料：提前 7 天以上的預約，幽靈率 32.2%。
- **推論**：使用者在意的是「被別人訂走」的風險，不是重複操作本身。他們提的解法（一次訂一整年）能消除這個風險，但這些預約會落在提前最久的區段，可能讓幽靈預約變多（INS-05）。「怕訂不到」和「先佔房」可能是同一個循環的兩面。
- **資料**：`ghost_by_lead_time` 提前 7 天以上 32.2%（215／667）、當天 7.2%（128／1,772）（`sql/ghost_by_lead_time.sql`）。這組數字是張力，不是佐證。
- **反例或張力**：基準資料沒有把固定會議和一般預約分開；固定會議的出席可能比一般的提前預約穩定，32.2% 不一定適用。MET-10 是「不得上升」的護欄，任何讓人提前訂更遠的設計都會直接碰到它。
- **信心**：低。2 則、2 家租戶，而且基準數字和「一次訂很遠」的方向相反。
```

（MET-10 幽靈預約率是指標編號，Ch 18 會定義，先當名字讀。）每一欄擋掉一種常見的錯：

| 欄 | 寫什麼 | 沒有它會怎樣 |
|---|---|---|
| 支持、則數、原句 | FB 編號、不重複的則數、逐字引文 | 「很多人說」無從核對；`trace.py cite` 沒東西可查 |
| 觀察 | 回饋寫了什麼、資料量到什麼 | 推論混進事實，讀的人分不出哪句能挑戰 |
| 推論 | 為什麼會這樣 | 卡片退化成主題表，下一步只能對著症狀想解法 |
| 資料 | 基準數字與 SQL 檔名，或寫「無」 | 則數被讀成盛行率 |
| 反例或張力 | 衝突的回饋或數字 | 只挑支持自己的證據 |
| 信心 | 套用檔頭的判準 | 「高」「低」變成語氣，不是判斷 |

INS-06 示範了兩件容易漏的事。第一，**數字可以是反方證據**：32.2% 寫在資料欄，但明講「是張力，不是佐證」。第二，**使用者提的解法寫在推論裡當線索，不當需求**：「一次訂一整年」告訴我們他怕什麼（被訂走），不告訴我們該做什麼。格式是 PM 在 prompt 裡給定的（`runs/ch12_insights/prompt.md`）；信心判準的內容、卡片怎麼切、每張卡的推論，是 Claude 提的。這個分工記在 insights-review.md 的第一張表。

## 二、第一次呼叫：列了 Write，不等於能寫檔

第一次呼叫要 Claude 把草稿存成 `insights.md`、自己跑 `trace.py cite` 修到沒有 FAIL。三次呼叫的基本資料：

```bash
uv run python - <<'EOF'
import json
for r in ("ch12_insights_attempt1", "ch12_insights", "ch12_problem"):
    m = json.load(open(f"runs/{r}/MANIFEST.json", encoding="utf-8"))
    x = m["result"]
    print(r, m["started"][11:16], f"turns={x['num_turns']}", f"out={x['output_tokens']}",
          f"${x['total_cost_usd']:.4f}", f"denials={x['permission_denials']}", f"result_chars={x['result_chars']}")
EOF
```

```
ch12_insights_attempt1 00:17 turns=5 out=18615 $0.7958 denials=1 result_chars=896
ch12_insights 00:20 turns=5 out=21726 $0.6283 denials=0 result_chars=8836
ch12_problem 00:26 turns=5 out=11829 $0.4820 denials=0 result_chars=6930
```

第一次花了一萬八千多個輸出 token，回覆卻只有 896 字元。看它的最後一行：

```bash
tail -n 1 runs/ch12_insights_attempt1/result.md
```

```
請允許寫入這個檔案，或告訴我改存哪裡。允許後我會直接存檔、跑 `python3 trace.py cite insights.md --csv batch1.csv`，修到沒有 FAIL 為止，再貼出 insights.md 全文和 trace.py 最後一次的輸出。
```

整份草稿寫好了，卡在存檔那一步：`output.json` 的 `permission_denials` 有一筆 Write，它原本要寫的內容原樣取出存在 `denied_write_insights.md`（MANIFEST 的 `files` 欄有說明）。指令有 `--tools "Read,Write,Edit,Bash,Skill"`，沒有 `--permission-mode acceptEdits`（MANIFEST 的 `command` 欄）。`claude -p` 是非互動模式，沒有人能按「允許」，Write 一律被拒；Claude 沒有硬闖，回了摘要、請求授權。金額是依官方價目換算的等值金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費，[Ch 9](./09-cost-per-successful-task.md) 說過只能當上界讀。

第二次只改 prompt 的兩處（`diff` 兩份 `prompt.md` 可以看到；指令另外把 `--max-turns` 從 20 降到 12，見 `command.sh`）：寫完存檔、自己用 trace.py 核對的那兩行，換成只讀檔、不寫檔、不執行指令、把整份洞察卡直接寫在回覆裡；trace.py 的說明也改成 PM 收到草稿後會自己跑。這也把「寫的人」和「核對的人」分開，[Ch 5](./05-grounding-check.md) 說過不要讓同一個模型自己核對自己。

[Ch 0](./00-environment-setup.md) 在同一天另外做了權限實驗（`runs/ch00_permissions`，KEY_NUMBERS §E）：只列 `--tools Read,Write` 時 Write 被拒；加 `--permission-mode acceptEdits` 才寫得進去；要跑 Python 還得用 `--allowedTools "Bash(python3 *)"` 這種窄規則放行。從那之後，PM 工作呼叫才加上 `acceptEdits` 與窄的放行規則；本章三次呼叫在那之前，指令照實留在 MANIFEST。要讓 Claude 寫檔，三件事一起想：工作目錄裡不放原始個資（洞察卡兩次的工作目錄只有去識別後的 `batch1.csv`、主題表、基準數字摘錄與 `trace.py`，問題陳述那次換成定案的洞察卡、`batch1.csv`、基準數字摘錄與起點卡，見 MANIFEST 的 `inputs`）；放行規則越窄越好，例如 `--allowedTools "Bash(uv run python scripts/*)"`，不要用 `bypassPermissions`；被拒不是壞事，它證明 `-p` 不會在沒人看的時候亂寫檔。

拿被拒的那份和第二次的草稿比卡片怎麼切（左欄第一次、右欄第二次）：

```bash
paste -d'|' <(grep -o '^| INS-0[1-8] | [^|]*' runs/ch12_insights_attempt1/denied_write_insights.md) \
  <(grep -o '^| INS-0[1-8] | [^|]*' runs/ch12_insights/result.md | cut -d'|' -f3)
```

```
| INS-01 | FB-01、FB-05、FB-08、FB-11、FB-13 | FB-01、FB-03、FB-05、FB-17 
| INS-02 | FB-04、FB-19、FB-21、FB-24、FB-25 | FB-08、FB-11、FB-13、FB-16 
| INS-03 | FB-02、FB-07、FB-11、FB-20、FB-25 | FB-04、FB-19、FB-21、FB-24、FB-25 
| INS-04 | FB-06、FB-14、FB-22、FB-26、FB-28 | FB-02、FB-07、FB-11、FB-20、FB-25 
| INS-05 | FB-15、FB-29 | FB-06、FB-14、FB-22、FB-26、FB-28 
| INS-06 | FB-12、FB-17、FB-24 | FB-15、FB-29 
| INS-07 | FB-04、FB-20、FB-21、FB-27 | FB-09、FB-12、FB-17、FB-24 
| INS-08 | FB-27 | FB-27 
```

輸入相同、prompt 只差寫檔方式，切法就不一樣。第一份把 FB-08（編輯按鈕藏太深）、FB-13（格子太小點錯）併進手機那張，另外切出一張「時區與設備出錯時，代價落在不在場的人身上（客戶、海外同事）」（第一次的 INS-07）；第二份把「功能有，但找不到」獨立成 INS-02。第一份的聊天工具卡（第一次的 INS-06）沒收 FB-09，第二份收了：prompt 的規則是：「業務轉述的解法」（例如要求加 AI）不是洞察的支持。第一份讀成業務轉述一律不算（它的檔頭寫「業務轉述（channel = sales_note）不計入支持」），第二份讀成轉述的情境可以算、解法不算。兩種讀法都說得通，定案採第二種，寫進信心判準的檔頭。規則有兩種讀法時，模型不會告訴你它選了哪一種。

兩份都能過下一節的引用核對。**切法沒有標準答案，選哪一種是 PM 的判斷**；你重跑會得到第三種切法，這是正常的，教的是怎麼審。

## 三、核對引用：全綠能證明什麼

PM 收到第二次的回覆，存成檔案前先跑引用核對（四項檢查 [Ch 5](./05-grounding-check.md) 講過），並和凍結的核對輸出比一次：

```bash
uv run python scripts/trace.py cite runs/ch12_insights/result.md --csv data/feedback/deid/batch1.csv \
  | tee /dev/stderr | diff -q - runs/ch12_insights/cite_draft.txt && echo "和 cite_draft.txt 相同"
```

```
cite runs/ch12_insights/result.md ← data/feedback/deid/batch1.csv（30 則回饋；檢查 8 張表、8 列）
  [OK  ] 第 18 行 INS-01：支持 4 則、則數 4、引文逐字 4/4
（略：INS-02～INS-07 都是 OK）
  [OK  ] 第 102 行 INS-08：支持 1 則、則數 1、引文逐字 1/1
總計：OK 8、WARN 0、FAIL 0
和 cite_draft.txt 相同
```

一次全過。Ch 5 看過同樣的事：引用格式這一層，Claude 做得很好。

腳本有沒有牙齒？在副本上把 FB-28 的「三成」改成「四成」：

```bash
W=/tmp/aipm/ch12
mkdir -p $W
cp artifacts/insights.md $W/bad1.md
sed -i '' 's/「大約三成最後沒有人出現/「大約四成最後沒有人出現/' $W/bad1.md
uv run python scripts/trace.py cite $W/bad1.md --csv data/feedback/deid/batch1.csv | grep -A1 '\[FAIL\]'
```

```
  [FAIL] 第 87 行 INS-05：支持 5 則、則數 5、引文逐字 4/5
         - (b) 不在 FB-28 原文裡：「大約四成最後沒有人出現，但系統上看起…」；「大約」之後，引文是「四成最後沒有人出」，原文是「三成最後沒有人出」
```

（`sed -i ''` 是 macOS 的寫法；Linux 改成 `sed -i`。）抓到了，連第一個不同的字在哪都指出來。

換一種錯：把 FB-23（業務轉述「趕快加 AI」）塞進 INS-07 當支持，則數跟著改成 5，引文照抄原文：

```bash
cp artifacts/insights.md $W/bad2.md
sed -i '' 's/| INS-07 | FB-09、FB-12、FB-17、FB-24 | 4 | /| INS-07 | FB-09、FB-12、FB-17、FB-23、FB-24 | 5 | 「建議產品趕快加 AI。」（FB-23）<br>/' $W/bad2.md
uv run python scripts/trace.py cite $W/bad2.md --csv data/feedback/deid/batch1.csv | grep -E "INS-07|總計"
```

```
  [OK  ] 第 115 行 INS-07：支持 5 則、則數 5、引文逐字 5/5
總計：OK 8、WARN 0、FAIL 0
```

全綠。腳本查的是「這句話是不是真的出自這一則」，不是「這一則能不能支持這張卡」。解法先行的回饋當成支持，只有人讀得出來。全綠還證明不了另一件更重要的事：推論對不對。第二次草稿全綠，但 INS-05 的推論是錯的，下一節的第一條就是它。

## 四、草稿到定案：人改的是判斷，不是引用

insights-review.md 記了六條。這裡看三條最有代表性的。

### 推論漏了一個現有的機制

INS-05 的推論，草稿（`runs/ch12_insights/result.md` 第 69 行）寫：「預約越提前，計畫越可能改變；而釋放房間要使用者主動去取消，不取消也沒有任何後果，所以提前訂的預約最容易變成幽靈。」可是同一張卡的資料欄，草稿自己引了「MET-10 幽靈預約率 16.9%（943/5584，released 943，sql/met10_ghost_rate.sql）」：943 筆幽靈預約全部被系統釋放了。數字在它眼前，推論卻和數字衝突。定案（`artifacts/insights.md` 第 90 行）改成：系統的釋放要等到會議開始後 15 分鐘，事前查行事曆的人看到的仍然是全滿。小標也跟著改；這一改，牽出了第五節的矛盾。

### 信心判準被 PM 改寫

草稿的判準規定：已經符合高的條件、卻有回饋或數字直接挑戰這張卡的主張時，降為中。INS-01（手機訂房）因此被 FB-18 拉到中：客戶甲的行政說「我們公司大家都是用電腦訂，手機版很少人在用，改手機版應該不急」。PM 不接受：FB-18 是一家租戶一位行政的說法，挑戰的是「手機版急不急」，而跨 36 家租戶的手機轉換率（MET-15 51.4%，KEY_NUMBERS §B；桌機 67.6%，凍結的 `runs/ch12_insights/baseline_excerpt.json` 裡 MET-15 的 `web_value`）已經直接量到落差。定案把判準改成：

> 反例如果只代表單一租戶的說法、而跨租戶的資料已經直接量到這個現象，不降級，但反例要寫在卡上。

這是判斷，不是事實；你可以不同意。重點是判準寫在檔頭，不同意的人知道要挑戰哪一句。

判準有一半是可以數的：則數、租戶數。另一半（資料有沒有直接量到、方向是否相反）要讀。讓腳本數能數的那一半：

```bash
uv run python - <<'EOF'
import csv, re
fb = {r["id"]: r for r in csv.DictReader(open("data/feedback/deid/batch1.csv", encoding="utf-8"))}
md = open("artifacts/insights.md", encoding="utf-8").read()
said = {m[1]: m[2] for m in re.finditer(r"^\| (INS-\d\d) \| [^|]+ \| \d+ \| \d+ \| (.) \|", md, re.M)}
for m in re.finditer(r"^\| (INS-\d\d) \| (FB-[^|]+) \| ", md, re.M):
    ids = re.findall(r"FB-\d\d", m[2])
    n, t = len(ids), len({fb[i]["tenant"] for i in ids})
    cap = "低" if n < 2 or t == 1 else ("可到高" if n >= 4 and t >= 3 else "最多中")
    sales = [i for i in ids if fb[i]["channel"] == "sales_note"]
    print(f"{m[1]}  則數 {n}  租戶 {t}  機械判準：{cap:<4} 定案：{said[m[1]]}  {'業務轉述 ' + '、'.join(sales) if sales else ''}")
EOF
```

```
INS-01  則數 4  租戶 3  機械判準：可到高  定案：高  
INS-02  則數 4  租戶 2  機械判準：最多中  定案：中  
INS-03  則數 5  租戶 3  機械判準：可到高  定案：高  
INS-04  則數 5  租戶 4  機械判準：可到高  定案：中  
INS-05  則數 5  租戶 4  機械判準：可到高  定案：高  
INS-06  則數 2  租戶 2  機械判準：最多中  定案：低  
INS-07  則數 4  租戶 3  機械判準：可到高  定案：中  業務轉述 FB-09
INS-08  則數 1  租戶 1  機械判準：低    定案：低  
```

腳本給的是上限，定案從沒超過上限。沒到上限的三張，原因都在要讀的那一半：INS-04 的重訂率量不到「到場才發現設備不對」，INS-07 的基準期 `created_via` 全是 form、完全沒有聊天管道的數字，INS-06 的數字方向相反。這張表也順手提醒：INS-07 含一則業務轉述，要確認它只被當情境用。

### 草稿標了「不確定」，PM 去查清楚

草稿在 INS-01 寫漏斗的 strict_n、loose_n 是否受重複事件影響「要看 sql/funnel.sql 的寫法」，在 INS-02 寫為了改時間而取消重訂算不算進 MET-11「要看 sql/met11_rebook_rate.sql 的定義」。PM 讀了 SQL 與 [metrics.md](./lab/artifacts/metrics.md)：漏斗以 session 計，不受影響；MET-11 不分原因，改時間的也算進去。insights-review.md 的說法：「Claude 把不確定的地方標出來是對的；把它查清楚是 PM 的工作。」另外兩條是補結構：多一節「資料線索」（「房名和海外據點同名」的租戶重訂率 6.98%，其他 4.28%，`baseline_excerpt.json` 的 `rebook_by_segment`；只有數字、沒有回饋提到，不成卡，列為待驗證假設。這個分群指會議室用城市命名、租戶在那個城市剛好也有據點；房名和據點是兩回事，北辰設計的三間會議室都在台北辦公室），以及「總覽」和「沒有進洞察卡的回饋」兩張表，讓 30 則都有去處。照收的判斷也要記：INS-04「設備錯了的後果是降級，不是重訂，所以重訂率是下限」是草稿自己想到的，PM 沒想到。

## 五、回饋說沒有，資料說有：寫成待驗證

INS-05 的推論一改，問題就浮出來。兩則回饋在要求一個機制：FB-06（2026-10-09，客戶甲的行政）寫「Tokyo 常常整個下午被同一個人訂走，可是我巡了三次都是空的。能不能設定開會時間過了 15 分鐘沒人報到，就自動釋放？」；FB-28（2026-11-24，客戶丙的 IT 管理員）寫「希望能有報到機制，或至少讓我們看得到誰常常訂了不來」。

batch1 的客戶甲就是示範租戶北辰設計（[data/feedback/README.md](./lab/data/feedback/README.md) 寫明），它在事件資料裡的 `tenant_id` 是 T01（[data/README.md](./lab/data/README.md) 與 insights.md 都寫明）。查它在基準期的報到（`checkin_recorded`，EVT-13）與釋放（`no_show_released`，EVT-14）事件（事件編號 Ch 19 會定義，先當名字讀），另外數 FB-06 寄出那天之前有幾筆：

```bash
sqlite3 -header -column data/events.db "
SELECT name, COUNT(*) AS n, SUM(ts < '2026-10-09') AS before_fb06, MIN(ts) AS first_ts
FROM events
WHERE tenant_id = 'T01' AND name IN ('checkin_recorded', 'no_show_released')
GROUP BY name;"
```

```
name              n    before_fb06  first_ts           
----------------  ---  -----------  -------------------
checkin_recorded  108  48           2026-09-01 16:08:48
no_show_released  24   9            2026-09-04 11:45:00
```

FB-06 寄出之前，北辰設計已經有 48 次報到、9 次自動釋放。釋放的是哪些房、開始後幾分鐘：

```bash
sqlite3 -header -column data/events.db "
SELECT json_extract(props, '$.room') AS room, COUNT(*) AS released,
       MAX(json_extract(props, '$.release_after_min')) AS after_min
FROM events WHERE tenant_id = 'T01' AND name = 'no_show_released' GROUP BY room;"
```

```
room    released  after_min
------  --------  ---------
Seoul   3         15       
Taipei  8         15       
Tokyo   13        15       
```

24 筆裡有 13 筆是 Tokyo，全部在開始後 15 分鐘釋放。FB-06 要求的「過了 15 分鐘沒人報到就自動釋放」，在這位行政抱怨的那間房，一字不差地存在。全部租戶呢：

```bash
sqlite3 -header -column data/events.db "SELECT name, COUNT(DISTINCT tenant_id) AS tenants, COUNT(*) AS n
  FROM events WHERE name IN ('checkin_recorded', 'no_show_released') GROUP BY name;"
```

```
name              tenants  n   
----------------  -------  ----
checkin_recorded  36       4641
no_show_released  35       943 
```

36 家租戶都有報到紀錄。FB-28 來自客戶丙；事件資料的 36 家租戶裡，對得上 batch1 的只有北辰設計（作者拿 `data/feedback/raw/batch1.csv` 的租戶名對過 `tenants` 表），客戶丙自己的設定這裡查不到；但「沒有報到機制」至少不是整個產品的狀況。

這時最容易犯兩種錯。**相信回饋**：問題陳述寫「目前沒有報到機制」，方案討論會上有人提「做報到與自動釋放」，排進路線圖，做完才發現早就有了。**相信資料**：在卡上寫「FB-06 的要求已經實作，結案」，等於說行政巡了三次房是自己的問題。兩種都是替其中一邊做了決定。資料只說明事件有發生，沒說明使用者知道。定案寫的是：

> FB-06 要求「過了 15 分鐘沒人報到就自動釋放」，FB-28 希望「能有報到機制」；但事件資料裡報到（EVT-13）與開始後 15 分鐘釋放（EVT-14）已經存在……兩種解讀：租戶不知道有這個機制（和 INS-02「有，但找不到」同一型），或資料與回饋描述的不是同一套設定。在核對清楚之前，問題陳述不寫「目前沒有報到機制」。

（引自 [insights.md](./lab/artifacts/insights.md) INS-05 的「反例或張力」，中間略去 SQL 那一段。）三個寫法上的決定：

1. **兩邊都寫，各自標出處**：回饋附 FB 編號與原句，資料附查詢。
2. **列出至少兩種解讀，每一種都指得出怎麼查**：問客戶甲的行政知不知道會自動釋放、釋放後畫面上看不看得到；請客戶丙說明「匯出的紀錄」是哪一張報表、什麼條件算「沒有人出現」。
3. **下游文件避開未定的那一句**：問題陳述的阻礙欄寫「要到開始後 15 分鐘才被釋放，事前看都是滿的」，這句兩種解讀下都成立；「目前沒有報到機制」只在一種解讀下成立，不寫。

如果第一種解讀成立，這是**可發現性**（discoverability）問題：機制做了，使用者不知道。它和 INS-02（編輯按鈕藏在第三層、預設值找不到）是同一型，解法空間完全不同：不是再做一個報到功能，是讓人知道、看得到。回饋告訴你使用者感覺到什麼，資料告訴你系統做了什麼，兩者對不上的地方，往往就是產品最該看的地方。

## 六、問題陳述：六欄、依據、解法句改寫

### 句型與依據欄

句型是 PM 在 prompt 裡給定的（`runs/ch12_problem/prompt.md`）：

> 「〔使用者〕在〔情境〕想要〔進展〕，但〔阻礙〕，目前〔替代做法〕，代價是〔代價〕。」

定案的 PRB-01 填好之後長這樣（`artifacts/problem-statement.md` 原文）：

> 租戶裡自己訂房的員工、主管與行政，在臨時要約會議（常常人不在座位上、用手機）或要和其他時區的人、用特定設備開會時，想要一次就訂到時間、人數、設備都對的房間，但手機上要經過好幾步、有些入口藏得很深，系統只顯示台北時間、換算要自己來，選房時又看不到每間的容量與設備，目前他們延後回電腦訂、自己換算或在訊息裡再問一次、一間一間點進去看，訂錯了就取消重訂或到場臨時補救，代價是重訂（全部預約的 5.07%，跨時區的 8.87%）、會議降級或錯過、延後期間房間被別人訂走。

句子很長，所以下面再用 `| 欄位 | 內容 | 依據 |` 拆開，每一格依據都要指得出 FB、INS，或基準數字附 SQL 檔名；指不出的寫「（缺依據）」，不自己補。問題陳述裡不寫解法。「情境」「進展」借自 JTBD（Jobs to Be Done）的想法：使用者「僱用」產品去完成一件事，情境比使用者屬性更關鍵。「替代做法」和「代價」是 PM 最需要的兩欄：替代做法說明使用者現在怎麼過下去，代價說明值不值得解。

這些規則可以寫成一支檢查。存成 `$W/prb_check.py`：

```bash
cat > $W/prb_check.py <<'EOF'
import re, sys
FIELDS = ("使用者", "情境", "進展", "阻礙", "替代做法", "代價")
SOLUTION = ("AI", "一句話", "聊天機器人", "報到機制", "自動釋放", "應該做", "需要做")
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8").read()
    print(path)
    for sec in re.split(r"\n(?=## )", text):
        head = sec.splitlines()[0]
        rows = re.findall(r"^\| (" + "|".join(FIELDS) + r") \| (.*) \| (.*) \|$", sec, re.M)
        if not rows:
            continue
        no_basis = [f for f, content, basis in rows
                    if not re.search(r"FB-\d\d|INS-\d\d|sql/", basis) and "缺" not in content + basis]
        gaps = [f for f, content, basis in rows if "缺" in content + basis]
        sents = re.findall(r"^> (.*)$", sec, re.M)
        sol = sorted({w for s in sents for w in SOLUTION if w in s})
        name = re.search(r"PRB-\d\d|示範改寫", head)[0]
        print(f"  {name:<6} 欄位 {len(rows)}  沒依據 {no_basis or '無'}  標缺 {gaps or '無'}  問題句裡的解法詞 {sol or '無'}")
EOF
uv run python $W/prb_check.py runs/ch12_problem/result.md artifacts/problem-statement.md
```

```
runs/ch12_problem/result.md
  PRB-01 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 無
  PRB-02 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 無
  PRB-03 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 無
  示範改寫   欄位 6  沒依據 無  標缺 ['使用者', '情境', '進展', '阻礙', '替代做法', '代價']  問題句裡的解法詞 無
artifacts/problem-statement.md
  PRB-01 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 無
  PRB-02 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 無
```

草稿和定案都乾淨。每個候選問題的代價欄都有一段標「（缺依據）」，例如 PRB-01 的「降級、錯過、被訂走的次數：（缺依據）」。這是好現象：代價裡最痛的那部分（會議開不成）事件資料量不到，照實標出來，比用重訂率硬撐好。這支腳本的極限和 `trace.py cite` 一樣：查得到「有沒有標依據」，查不到「依據撐不撐得起這句話」；解法詞清單也抓不到換個說法的解法（「缺少智慧推薦」）。動手練習 2 讓你對改錯的副本跑一次。

### 三個候選併成兩個

草稿提了三個候選：手機臨時訂房（INS-01、02）、跨時區與設備（INS-03、04）、幽靈預約（INS-05）。PM 把前兩個合併成 PRB-01「訂房摩擦：一次訂不對」，理由是三種阻礙發生在同一個時刻（下訂的當下要把時間、人數、設備對好），產生同一種代價（訂錯、重訂、會議開不成原樣），FB-25 一句話裡就同時遇到兩種：「要先找有視訊設備的房間，再自己算首爾時間，兩件事都要記在腦袋裡，常常顧了一個忘了另一個。」分開寫，兩個問題會共用同一批代價數字，[Ch 14](./14-prioritization.md) 排序時被算兩次。合併的代價是問題變寬，所以阻礙欄刻意拆成 (1)(2)(3) 三項，排序時還能分開評估。

### 用同一種單位比大小

草稿的「先處理哪一個」表，PRB-01 寫「用手機開過預約頁的使用者 861 人」，PRB-03 寫「有過幽靈預約的使用者 490 人」。兩個數字都出自 `sql/reach_segments.sql`（凍結的 `runs/ch12_insights/baseline_excerpt.json` 的 `reach_segments`，下面的 231 也是），但 861 量的是「用過某種裝置」，490 量的是「遇過某個問題」。拿來比，PRB-01 看起來比較大，其實是單位不同。同一張表裡，同一種單位的是「有過幽靈預約的使用者」490 人對「有過訂錯重訂的使用者」231 人；筆數也一樣，幽靈預約 943 筆（MET-10 的分子）對訂錯重訂 319 筆（MET-11 的分子，KEY_NUMBERS §B）。

定案先寫明「**PRB-02 不比 PRB-01 小**」，再講為什麼仍先做 PRB-01：可行性已經評估過（Part 2 評的就是它）、下一步是方案比較而不是調查、本專案團隊碰得到阻礙。PRB-02 的第一步是**調查**第五節的矛盾，由預約規則的負責人與客戶成功窗口處理；MET-10 列為 PRB-01 方案的護欄，讓訂房變容易，不能讓隨手佔房變多。

定案的 PRB-02 問題句寫「代價是被佔掉的房間時數一個月比一個月多（9～11 月 323.5、369.0、439.5 小時）」，比較段也說「幽靈預約的房間時數三個月持續上升」。數字沒錯，但容易被讀成「越來越嚴重」。換成比例看（按會議日期歸月；MET-10 按建立時間歸週，口徑不同）：

```bash
sqlite3 -header -column data/events.db "SELECT strftime('%Y-%m', start_ts) AS month, SUM(cancelled_ts IS NULL) AS live,
  SUM(checked_in = 0 AND cancelled_ts IS NULL) AS ghosts,
  ROUND(100.0 * SUM(checked_in = 0 AND cancelled_ts IS NULL) / SUM(cancelled_ts IS NULL), 1) AS ghost_pct
  FROM bookings GROUP BY month;"
```

```
month    live  ghosts  ghost_pct
-------  ----  ------  ---------
2026-09  1625  270     16.6     
2026-10  1907  316     16.6     
2026-11  2052  357     17.4     
```

幽靈筆數和 `sql/problem_costs.sql` 的逐月數字一致，比例卻大致持平：「一個月比一個月多」主要是預約變多了。這一點定案沒有寫，是本章重跑時補的；它不改變「PRB-02 不比 PRB-01 小」，但拿「持續惡化」當理由就站不住。

### FB-23：把「加 AI」改寫成問題

FB-23 為什麼不是問題陳述，草稿列了四點，定案照收：它講的是解法；理由是「競品有」，那是比較結果，不是使用者遇到的阻礙；說話的是經過業務轉述的 IT 主管，不一定是訂房的人；真正可用的訊息是流失風險（「明年考慮換掉」），那是代價的線索。改寫分兩步。第一步，套進句型，缺的照實標出來（定案原文）：

> 〔缺：客戶丙裡受影響的是誰〕在〔缺：哪一個訂房或管房間的情境〕想要〔缺：想完成什麼〕，但〔缺：現行系統卡在哪一步〕，目前〔缺：怎麼繞過去〕，代價是〔缺：日常的代價〕，以及客戶丙表示明年可能換掉系統（FB-23）。

草稿停在這裡，還寫明客戶丙另外三則回饋「只能當作回頭追問時的線索，不能直接拿來填上面的空格」：正確，但六格全空，拿它什麼都決定不了。PM 補了第二步：客戶丙在 batch1 還有三則回饋（FB-03 手機步驟多、FB-19 倫敦夏令時間算錯整場錯過、FB-28 約三成預約沒人出現），拿來寫一句**候選問題句**，每一格標「假設」，帶回去問。如果客戶丙確認是時差與手機，這句話落進 PRB-01，「加 AI」變成 PRB-01 的一種可能解法，在 Ch 13 和其他解法一起比；如果客戶丙說的是幽靈預約，它落進 PRB-02，AI 多半幫不上忙。回頭問的三個問題（草稿提的，定案照收）都問過去的具體經驗，不問「你們想要什麼」：

1. 你們看到競品的 AI 助理做到了哪件事，是現在用我們系統做不到或很費工的？最近一次遇到的具體例子是什麼？
2. 那件事現在是誰在做、怎麼做？花了多少時間，或出過什麼錯？
3. 「明年考慮換掉」是誰決定、會看哪些條件、在什麼時間點決定？

定案在「為什麼先處理 PRB-01」末尾加了一條防線：

> FB-23 的「加 AI」不影響這個排序：它還沒有被改寫成問題，不能拿來替任何一個候選問題加分。

## 底層機制：為什麼引用全對、推論還會錯

洞察卡上的東西分三層，可檢查的程度不同：

```
  層          例子                                  誰能檢查                 怎麼檢查
  ─────       ─────                                 ─────                    ─────
  原句        「走過去一看根本沒人。」（FB-14）      腳本                     trace.py cite 逐字比對
  資料        MET-10 16.9%（sql/met10_ghost_rate）  腳本                     重跑 SQL，數字要一樣
  推論        釋放要使用者主動取消                  人，或新的證據           讀定義、查事件、問使用者
```

前兩層有確定的答案，第三層沒有。模型寫推論時，用的是它對「一般預約系統」的印象，加上你給它的輸入。看看第二次草稿的輸入裡，關於「釋放」有什麼：

```bash
grep -o '"released": [0-9]*' runs/ch12_insights/baseline_excerpt.json
grep -c "釋放\|報到" runs/ch12_insights/baseline_excerpt.json
grep -o "FB-06 的「[^」]*」是使用者提的解法" artifacts/themes.md
```

```
"released": 943
0
FB-06 的「過了 15 分鐘沒人報到，就自動釋放？」是使用者提的解法
```

基準數字摘錄裡只有一個叫 `released` 的欄位，沒有任何一處說明「釋放」是什麼、什麼時候發生；PM 定案的主題表則把 FB-06 的自動釋放標成「使用者提的解法」，讀起來就像系統沒有這個功能。Claude 照著輸入的框架推，推出了一個和數字衝突的解釋，而且引用一字不差。這不是 Claude 特有的錯：Ch 6 的一頁需求（PM 定案的）也把「報到、自動釋放」放在「不做」，同樣讀成系統沒有。

兩個對策都便宜。第一，給模型數字時一併給**定義**（[metrics.md](./lab/artifacts/metrics.md) 的 MET-10 寫明分子「應等於 `no_show_released` 的筆數」）。第二，推論欄的每一句，PM 問一次「如果這句是錯的，哪個數字會不一樣」，再去查那個數字。第二次呼叫（問題陳述）站在 PM 改定後的洞察卡上，草稿的 PRB-03 就直接寫對了「要到會議開始後 15 分鐘才被釋放」，也照抄了矛盾與兩種解讀。這是**分兩次呼叫、中間讓人改定**的價值：錯在上游被改掉，下游就不會繼承。

## 對比與取捨

| 做法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 主題表直接進方案比較 | 少一步 | 方案只能對著症狀打分；FB-06 這種矛盾不會浮現 | 問題已有共識、只差選解法 |
| **洞察卡＋問題陳述（本章）** | 觀察可核對、推論可挑戰；信心判準公開；代價與替代做法逼人講清楚值不值得解 | 多兩份文件；推論與合併仍要人判斷 | 一批新回饋要決定方向 |
| 只用 JTBD 描述「想完成的工作」 | 情境與進展寫得好，不會被功能清單綁住 | 本課讀到的摘要沒有要求出處、替代做法與代價欄 | 訪談前後整理使用者的動機 |
| 機會解法樹（opportunity solution tree） | 把機會和解法分層，一個機會比多個解法 | 機會容易寫成偽裝的解法（「需要 AI 推薦」） | 持續探索、要和團隊對齊時 |

為什麼不讓 Claude 一次從主題表寫到問題陳述？第四節的 INS-05 是答案：推論錯在洞察卡那一層，一次生成的話，錯的推論會直接寫進阻礙欄（「目前沒有報到機制」），而問題陳述的檢查腳本只看有沒有標依據，抓不到。為什麼不讓腳本決定信心？腳本只給得出上限（第四節）。

## 踩雷集錦

1. **引用全綠當成洞察正確**：`trace.py cite` OK 8 的那份草稿，INS-05 的推論和它自己引的數字衝突。腳本證明「這句話出自這一則」，不證明「從這些話推得出這個解釋」。
2. **回饋說沒有，就寫「目前沒有」**：FB-06 要的自動釋放，北辰設計在那封信之前已經有 9 次。回饋和數據矛盾時，兩邊都寫、列出解讀與查法，下游文件避開只在一種解讀下成立的句子。
3. **用不同單位比大小、拿數量當趨勢**：「用手機開過預約頁 861 人」對「有過幽靈預約 490 人」量的不是同一件事；幽靈預約 270 → 357 筆，比例只從 16.6% 到 17.4%，主要是預約變多。比較用同一種單位，看趨勢先看分母。
4. **讓解法先行的回饋替問題加分**：把 FB-23 塞進 INS-07，引用核對照樣全綠。業務轉述只算它轉述的使用者情境；「加 AI」改寫成問題之前，不替任何候選問題加分。
5. **列了工具就以為能寫檔**：`--tools` 裡有 `Write`，`-p` 下照樣被拒。要寫檔得給 `acceptEdits`，跑腳本得用窄的 `--allowedTools`；或者乾脆讓 Claude 把全文寫在回覆裡。

## 進階：沒有數字的洞察、分租戶查證、包成 skill

- **沒有數字不等於沒有問題**。INS-07（會議在聊天裡決定、在另一個 app 執行）有 4 則、3 家租戶，FB-12 的 IT 自己寫了 LINE 機器人，但基準期 `created_via` 全是 form，資料一個數字都給不了，所以沒成為候選問題。這是「證據的缺席」，不是「缺席的證據」（pstack Ch 7 引的那句 Don't turn an absence of evidence into evidence of absence）。它留在卡上，等試點或訪談補證據。
- **分租戶才回答得了 FB-18**。FB-18 說客戶甲「手機版很少人在用」，定案只用跨租戶的 30.0% 回答了一半。分租戶的查詢在動手練習 1；[Ch 39](./39-sql-product-questions.md) 會系統地練。
- **Ch 21 會把這一章包成 skill**。參考版本在 `skills/pm-problem-framing/SKILL.md`，已經寫進本章的教訓：觀察與推論分開、單則降為待驗證假設、「回饋和數據矛盾時寫成待驗證，不假設哪邊對」、問題陳述不寫解法。

## 動手練習

1. **替 FB-18 查分租戶的手機占比**：仿照 `sql/met14_mobile_share.sql`，只查基準期的 `events`，比較 T01 和其他 35 家租戶的手機 session 占比。先預測：如果 FB-18 說得對，T01 的占比應該比全體的 30.0%（MET-14，KEY_NUMBERS §B）高還是低？查完之後，INS-01 的「反例或張力」該怎麼改寫？
2. **預測再跑**：在 `$W` 的副本上做兩件事，各自先預測再跑。(a) 把 insights.md 裡 INS-08 的則數從「1（單則）」改成「1」，跑 `trace.py cite`。(b) 把 problem-statement.md 的 PRB-01 問題句「，但手機上要經過好幾步」改成「，但系統沒有 AI 助理、手機上要經過好幾步」，再把 PRB-02 情境欄的依據換成「客服常聽到」，跑第六節的 `prb_check.py`。
3. **改寫一句你身邊的解法句**：找一句你工作上聽過的「我們應該做 X」。先套六欄，缺的標〔缺〕；再寫三個問過去具體經驗的回頭問題。

<details>
<summary>練習 1、2 的提示</summary>

練習 1：作者存成 `$W/t01_mobile.sql`、用 `sqlite3 -header -column data/events.db < $W/t01_mobile.sql` 跑：

```sql
WITH s AS (SELECT tenant_id, json_extract(props, '$.session_id') AS session_id,
                  MIN(json_extract(props, '$.device')) AS device
           FROM events WHERE name = 'booking_page_viewed' GROUP BY tenant_id, session_id)
SELECT CASE WHEN tenant_id = 'T01' THEN 'T01' ELSE '其他 35 家' END AS tenant,
       SUM(device = 'mobile') AS mobile, COUNT(*) AS sessions,
       ROUND(100.0 * SUM(device = 'mobile') / COUNT(*), 1) AS mobile_pct
FROM s GROUP BY 1 ORDER BY 1 DESC;
```

```
tenant      mobile  sessions  mobile_pct
----------  ------  --------  ----------
其他 35 家  2795    9343      29.9      
T01         87      256       34.0      
```

北辰設計的手機占比 34.0%（87／256），不比其他租戶低，FB-18 的「很少人在用」連自家租戶都撐不起來；但 256 個 session 不多，而且這是合成資料。合理的改寫是把「客戶甲內部的手機占比不知道」換成這個數字，FB-18 留在卡上當一位使用者的觀感。

練習 2：(a) 是 FAIL：`(d) 只有一則支持，沒有標「單則」`。(b) 兩處都抓到：

```
  PRB-01 欄位 6  沒依據 無  標缺 ['代價']  問題句裡的解法詞 ['AI']
  PRB-02 欄位 6  沒依據 ['情境']  標缺 ['代價']  問題句裡的解法詞 無
```

</details>

## 本章重點整理

- 洞察卡把觀察（回饋原句、事件數字）和推論（我們的解釋）分欄寫；觀察可以被腳本核對，推論只能被新證據挑戰。
- 信心判準寫在檔頭再套用。則數與租戶數可以讓腳本算出上限，「資料有沒有直接量到、方向是否相反」要人讀；單則一律是待驗證假設。
- `trace.py cite` 全綠只證明引文逐字、則數對得上。解法先行的回饋當支持、推論和數字衝突，它都抓不到。
- 回饋和數據矛盾時（FB-06 要的自動釋放早就存在），兩邊都寫、列出解讀與查法，下游只寫在每種解讀下都成立的句子。這類矛盾常常指向可發現性問題。
- 問題陳述六欄：使用者、情境、進展、阻礙、替代做法、代價，每欄指得出依據，缺的標「（缺依據）」，不寫解法。比較候選問題用同一種單位，延後的問題不比較小時要直說。
- 「加 AI」這種解法句，先套句型標出缺口，再用同租戶的其他回饋寫候選問題句、帶回去問；改寫成問題之前，不替任何候選問題加分。
- 在 `claude -p` 裡，`--tools` 列了 `Write` 不等於有權限寫檔；分兩次呼叫、中間讓人改定，錯在上游被改掉，下游就不會繼承。

## 自我檢核

- [ ] 不看本章，說出洞察卡的六個欄位，以及「觀察」和「推論」的分界怎麼判斷。
- [ ] INS-04 的則數 5、租戶 4，信心卻是中。說出原因，以及什麼樣的數字出現會讓它升到高。
- [ ] 有人在方案討論會說「FB-06 和 FB-28 都要報到機制，先做這個」。你會拿出哪兩個查詢的結果？你建議的第一步是什麼？
- [ ] 草稿用 861 人對 490 人比較兩個候選問題。換成同一種單位，你會用哪兩組數字？比完之後結論是什麼？
- [ ] `trace.py cite` 對塞進 FB-23 的副本回報全綠。換你來審，你會用哪一句規則把它擋下來？

## 延伸閱讀

- **[Analyze Qualitative Data: Thematic Analysis](https://www.nngroup.com/articles/thematic-analysis/)** — Maria Rosala，Nielsen Norman Group（2022）
  - **讀哪裡**：「Code Types: Descriptive and Interpretive」，以及「Steps to Conduct a Thematic Analysis」的 Step 6（Evaluate Your Themes for Good Fit）
  - **學到什麼**：描述性編碼與詮釋性編碼（descriptive／interpretive codes）的區別，正好對應洞察卡的「觀察」與「推論」兩欄；Step 6 可以拿來檢查推論是否還貼著資料
  - **前提知識**：無
- **[Know Your Customers' "Jobs to Be Done"](https://hbr.org/2016/09/know-your-customers-jobs-to-be-done)** — Clayton M. Christensen、Taddy Hall、Karen Dillon、David S. Duncan，Harvard Business Review（2016）
  - **讀哪裡**：頁面摘要（全文需訂閱）：顧客「僱用」產品去完成一件工作、工作有功能面也有社會與情感面、情境比顧客屬性更關鍵；以及摘要裡的退休族換屋案例。只核對到摘要
  - **學到什麼**：問題陳述的「情境」「進展」兩欄從這裡來；把 FB-29「一次訂一整年」讀成「怕被訂走」，就是把功能要求還原成工作
  - **前提知識**：無
- **[Opportunity Solution Trees: Visualize Your Discovery to Stay Aligned and Drive Outcomes](https://www.producttalk.org/opportunity-solution-trees/)** — Teresa Torres，Product Talk（2023）
  - **讀哪裡**：「Understanding the Opportunity Space」裡的「What's the difference between an opportunity and a solution?」與「How do you test to make sure your opportunity is not a solution in disguise?」
  - **學到什麼**：「偽裝成機會的解法」的檢查法，可以直接拿來審 FB-23 的改寫與第六節的解法詞檢查；也預告 Ch 13 一個問題要比多個解法
  - **前提知識**：無
- **[The Design of Everyday Things（Revised and Expanded Edition）](https://www.hachettebookgroup.com/titles/don-norman/the-design-of-everyday-things/9780465050659/)** — Don Norman，Basic Books（2013）
  - **讀哪裡**：第 4 章 Knowing What to Do: Constraints, Discoverability, and Feedback；第 6 章 Design Thinking 的「Solving the Correct Problem」。本課只核對到書目與目錄（Open Library）
  - **學到什麼**：第 4 章的可發現性是第五節「機制存在、使用者不知道」那種解讀的理論名字；第 6 章「先解對問題」是整個問題陳述的理由
  - **前提知識**：無

問題陳述寫好了，PRB-01 指名要先處理。下一章讓 Claude 對著它發想三個形狀不同的方案，但在看到任何方案之前，先把評分標準寫下來、凍結。

→ [Ch 13 — 三個解法：擴散交給 Claude，收斂留給人](./13-three-solutions.md)
