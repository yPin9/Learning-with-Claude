# Ch 20 — 冷讀：讓沒有上下文的讀者找缺口

> **目標**：PRD 包（PRD、驗收情境、指標字典、事件規格）寫完、交給工程之前，請一個全新 context 的 Claude 扮第一次接觸這個產品的 RD，只讀這四份文件，先用三句話重述，再列出「必須用猜的地方」與猜錯會做出的錯誤實作。PM 讀重述找誤讀，把每一處分到**改 PRD／待決（附 owner 與期限）／明確不做**三桶，修完用同一份任務文字再冷讀一次，比較兩輪。你會看到 Ch 17 提過的 AC-22 錯誤是怎麼被抓到的、PM 自己在分桶時下錯的兩個決定，以及為什麼第二輪的問題變「細」了反而是該停手的訊號。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0。本章**沒有新的模型呼叫**；冷讀輸出來自凍結的 `runs/ch20_coldread/round1`、`runs/ch20_coldread/round2`（2026-12-03，配方 P、`claude-opus-5-5`、Claude Code 2.1.333、`--tools "Read"`）。分桶與修改是作者（寫這門課的 Claude）扮演 PM 做的，不是真人 PM；事件資料是**合成**的。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

到 Ch 19 為止，PM 手上有一整包規格：[prd.md](./lab/artifacts/prd.md)（v1.0，七條 Must 需求、B1–B9、後端重驗、失敗退路）、[acceptance.md](./lab/artifacts/acceptance.md)（AC-01～AC-23）、[metrics.md](./lab/artifacts/metrics.md)（MET-01～MET-16）、[events.md](./lab/artifacts/events.md)（EVT-01～EVT-14）。`trace.py chain` 與 `trace.py metrics` 全綠：每條 AC 都對到 REQ，每個 MET 都算得出來。

下週工程就要開工。後端工程負責人會問：「後端檢查沒過的時候，要不要送 EVT-02？」前端會問：「按『修改』之後，是在提案卡上改，還是跳去表單？」資料負責人會問：「改過的預約算一句話訂成的，還是表單訂成的？」如果這些答案不在文件裡，RD 不會停下來等，他會猜，然後照猜的做。猜錯的代價要到驗收、甚至上線看指標時才會浮現。

PM 自己讀不出這些洞。寫的人腦子裡有完整的上下文：審查紀錄、Ch 10 的資料分級決定、`grade.py` 怎麼判，讀到哪裡缺字，腦子會自動補上。Ch 17 的 AC-22 就是例子：acceptance.md 第一版拿「要視訊卻提 Taipei」當後端擋得下的例子，可是同一份文件的示範一才說過設備在正式環境驗不出來。寫的人看不到，第一次讀這份文件的人一眼就看到了。

這一章交出 [cold-read-log.md](./lab/artifacts/cold-read-log.md)：兩輪冷讀的凍結輸出、每一處的分桶與處理、兩輪比較，以及依它修過的 PRD（冷讀前 [prd-r1.md](./lab/artifacts/prd-r1.md) → 第二輪讀的 [prd-r2.md](./lab/artifacts/prd-r2.md) → 現在的 prd.md 第 1–9 節）。

## 先建立直覺：請沒來過的朋友照你寫的路線自己走到聚會地點

你在一家巷子裡的小酒館辦聚會，有個朋友沒來過。你傳了一段路線說明給他，然後在他出發前請他先做兩件事：用自己的話說一次他要去哪裡；把路線說明裡他得猜的地方圈出來，並說說猜錯會走到哪裡。

```
  路線說明                                     PRD 包
  ────────                                     ──────
  朋友沒來過、身邊沒人可問                      全新 context 的 Claude，只拿到四份檔
  「我要去二樓那家有藍色招牌的店」              三句話重述：做什麼、給誰、怎樣算做完
    → 其實在一樓（他自己不覺得在猜）              → 「AC 全部通過才算做完」（誤讀）
  「第二個路口右轉」：從捷運站出口算             「必須用猜的地方」：在哪、猜什麼、
    還是從大馬路算？                               我會怎麼猜
  猜錯會走到哪：隔壁巷的同名店                   可能的錯誤實作：MET-01 被灌水
  你的處理：                                     PM 的處理：
    改路線說明（寫清楚從 2 號出口算）              改 PRD
    「後門開不開要問老闆，明天回你」               待決：owner＋期限
    「停車我不寫，附近自己找」                     明確不做：寫理由，交給別份文件
  改完，請另一個沒來過的朋友再讀一次             用同一份任務文字，全新 context 再冷讀
```

最有用的通常是第一件事。朋友圈出來的地方，你多半能補；可是他說「我要去二樓」時，他根本不知道自己錯了，不會圈任何東西。重述抓的是讀者**沒察覺**的誤讀。

這個類比在三個地方失準：

1. **朋友真的會走一趟，冷讀的人只讀不做。**「猜錯會走到哪」是朋友親腳走出來的；Claude 的「可能的錯誤實作」是預測，沒有人照它寫過程式。它告訴你哪裡可能出事，不證明一定出事。
2. **朋友和你是兩個腦袋。**冷讀的 Claude 和起草 PRD 的是同一系列模型，雖然 context 是全新的，盲點可能和作者重疊。它找得到「文件裡沒寫」，找不到「大家都以為理所當然、其實錯了」的事。
3. **朋友迷路會打電話。**我們的任務文字刻意寫了「沒有人可以問」，逼它把每個疑問都寫成猜測；真實的新進 RD 會問，但只有在他意識到自己不懂的時候。

## 橋接：重述、找漏網例子、分流已經講過

> 這一節的機制在 [ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) 的「六、AI 當 tester amigo」、[ai_bdd Ch 18](../ai_bdd/18-clarify-skill.md) 的「拆開 speckit-clarify：怎麼挑題、怎麼問、怎麼寫回」與 [pstack Ch 6](../pstack/06-prompting-poteto-mode.md) 的「四、送出前校正：`/sharpen` 與 `/in-your-own-words`」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**冷讀整包給人看的規格，把發現分進三桶，並在已經凍結的規則旁邊修文件**。

三個舊章節各給了我們一塊：

- pstack Ch 6 的 `/in-your-own-words` 只做一件事：先重述目標，讓誤讀在寫程式之前就浮現（原文「A misreading shows up in the restatement, before any code exists.」）。冷讀任務的第 1 步就是它。
- ai_bdd Ch 29 讓 AI tester 在只放了 skill、`CLAUDE.md`、map、story 卡、glossary 與 feature 的乾淨 repo 裡找漏掉的例子，再由人把它的卡分成收下、合併、刪除、另開 story。冷讀照搬「乾淨的工作目錄＋人分流」，只是讀的是 PRD 包，分流的出口換成改 PRD、待決、不做。
- ai_bdd Ch 18 的 clarify 用 10 類題庫掃規格、一次問一題、每個答案寫回並標出落點。它適合「有人可以回答」的時候；冷讀刻意沒有人回答，讓讀者把所有猜測一次攤開，由 PM 回頭處理。

舊章節的對象都是給 coding agent 的 spec、map 與 prompt。本章的對象是給**人**（RD、QA、資料工程）的 PRD 包，而且其中一部分（B1–B9）已經被凍結的 prompt 與評測釘住，不能隨冷讀結果改字。

## 一、冷讀的設定：給什麼、不給什麼

兩輪用的是同一份任務文字（`runs/ch20_coldread/round1/prompt.md`，round2 一字不差）：

```
你是剛加入團隊的 RD（前後端都會寫），第一次接觸這個產品，沒有任何背景，也沒有人可以問。這個資料夾裡有一份 PRD 包，共四份文件：
（略：四份檔名）
明天你就要照這四份文件開工。請只根據這四份文件判斷；文件裡提到的其他檔案或腳本你拿不到，只有在「沒有它就做不下去」時才算一個問題。

任務：

1. 用三句話重述：這個功能要做什麼、給誰用、怎樣算做完。
2. 列出你開工時「必須用猜的地方」：文件沒寫清楚、文件之間互相矛盾、或寫了但你不知道要怎麼實作的地方。每一處寫出：在哪（檔名與章節、編號）、你必須猜什麼、你最可能怎麼猜、猜錯時可能做出的錯誤實作。

規則：

- 只列會影響實作或驗收結果的地方；不評論文筆，不提新功能建議。
- 最多 20 處，依影響大小排序。
（略：語言、不要寫檔、輸出格式）
```

每一句都在擋一種沒用的輸出：

| 任務文字 | 擋掉什麼 |
|---|---|
| 「沒有任何背景，也沒有人可以問」 | 讀者用常識替文件補洞，或把疑問寫成「建議和 PM 確認」就交差 |
| 「只有在沒有它就做不下去時才算」 | 四份文件引用了 `grade.py`、`render_context`、prompt 檔；不加這句，清單會被「我拿不到某某檔」塞滿 |
| 「我會怎麼猜」「可能的錯誤實作」 | 只有「這裡不清楚」的清單沒辦法排序；寫出錯誤實作，PM 才看得出代價 |
| 「不評論文筆，不提新功能建議」 | 冷讀變成審稿或腦力激盪 |
| 「最多 20 處，依影響大小排序」 | 清單無限長；後面會看到，這個上限也有副作用 |

指令是配方 P（Ch 0），工作目錄裡**只有**四份文件的副本，沒有上游產物、沒有原始資料，也沒有 repo 的其他檔案：

```bash
cat runs/ch20_coldread/round1/command.sh
```

```
#!/bin/sh
# 配方 P（BIBLE 第 4 節，含 2026-12-03 起的權限旗標）。在一個乾淨的工作目錄裡跑；
# 工作目錄裡只有下面複製進去的檔案（prompt.md 只經由 -p 傳入，不放進工作目錄）。
（略：一行註解，記作者實跑時的暫存工作目錄）
cp ai/ai_pm/lab/artifacts/prd-r1.md prd.md
cp ai/ai_pm/lab/artifacts/acceptance.md acceptance.md
cp ai/ai_pm/lab/artifacts/metrics.md metrics.md
cp ai/ai_pm/lab/artifacts/events.md events.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json --tools Read --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
```

`--tools Read` 讓它只能讀檔，結果寫在回覆裡（凍結成 `result.md`）；`--no-session-persistence` 與全新的工作目錄保證它看不到前一輪。兩輪的成本與時間記在各自的 `MANIFEST.json`：

```bash
uv run python - <<'EOF'
import json
for r in ("round1", "round2"):
    m = json.load(open(f"runs/ch20_coldread/{r}/MANIFEST.json", encoding="utf-8"))
    x = m["result"]
    print(r, m["started"], m["model"], m["claude_cli"].split()[0],
          "turns", x["num_turns"], "ms", x["duration_ms"],
          "in", x["input_tokens"], "out", x["output_tokens"],
          "usd", x["total_cost_usd"])
EOF
```

```
round1 2026-12-03T01:09:49+08:00 claude-opus-5-5 2.1.333 turns 5 ms 101764 in 48552 out 10259 usd 0.544051
round2 2026-12-03T01:14:42+08:00 claude-opus-5-5 2.1.333 turns 5 ms 107520 in 52413 out 10616 usd 0.5820615
```

一輪不到兩分鐘、等值成本約半美元（`claude -p` 回報的等值金額，以 2026-11 官方價目為準）。和一位 RD 開工後才發現規格矛盾、回頭重做的成本比，這是整條流程裡最便宜的檢查之一。

### 冷讀紀錄要釘住「讀的是哪一版」

`command.sh` 裡寫的是 `cp .../acceptance.md`，但那是當時的 acceptance.md；冷讀之後它被改了四處。如果不另存讀者當時讀到的版本，之後沒有人說得清「第一輪的第 2 處指的是哪一行」。所以 LAB 把每輪讀的版本另存成快照，MANIFEST 記 sha256：

```bash
uv run python - <<'EOF'
import hashlib, json
pairs = [("round1", "prd.md", "artifacts/prd-r1.md"),
         ("round1", "acceptance.md", "artifacts/acceptance-r1.md"),
         ("round1", "metrics.md", "artifacts/metrics.md"),
         ("round2", "prd.md", "artifacts/prd-r2.md"),
         ("round2", "metrics.md", "artifacts/metrics.md")]
for r, name, path in pairs:
    m = json.load(open(f"runs/ch20_coldread/{r}/MANIFEST.json", encoding="utf-8"))
    want = next(i["sha256"] for i in m["inputs"] if i["as"] == name)
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(r, name.ljust(14), path.ljust(28), want[:12], "OK" if got == want else "DIFF")
EOF
```

```
round1 prd.md         artifacts/prd-r1.md          a4a9c1cb4cba OK
round1 acceptance.md  artifacts/acceptance-r1.md   33308afc3c9b OK
round1 metrics.md     artifacts/metrics.md         1bbe4af43cfe OK
round2 prd.md         artifacts/prd-r2.md          1fb9be717096 OK
round2 metrics.md     artifacts/metrics.md         1bbe4af43cfe OK
```

表上沒列的兩個輸入是這條規矩的反例：events.md（兩輪讀的是同一版）與第二輪讀的 acceptance.md，冷讀之後又各被追加過和冷讀無關的內容（events.md 末尾 Ch 19 交叉檢查後補的「待加」節；acceptance.md 示範段的兩處更正），LAB 沒有另存當時的版本，現在的檔案和 MANIFEST 的 sha 對不上。追加的段落不在兩輪輸出引用的位置上，不影響本章的比對；但它說明了快照要在**冷讀當下**存，事後補不回來。

> **在 claude.ai 上做（依官方說明，查證日 2026-12-02；本課未實測）**：冷讀的關鍵是「全新、乾淨」。同一個專案裡的不同對話不共享 context，但專案知識庫是共享的（事實表 P-09），所以如果你的 PRD 專案裡放了審查紀錄或上游產物，在那個專案裡開新對話，讀者看得到它們，就不是冷讀了：改在專案外開對話，或另建一個只放這四份檔的專案。記憶預設是開的，而且專案裡的對話也會用到帳號層級的記憶（P-10），新建的專案也一樣；送出第一則訊息之前，可以在「+」選單關掉這段對話的 Memory（P-11）。無痕對話不讀也不寫記憶，只能在專案外開，但個人偏好（custom styles、personal preferences）仍然讀得到（P-12）。

## 二、先讀重述：讀者自己不知道的誤讀

PM 拿到輸出，第一件事不是看 20 處清單，是讀三句話重述。第一輪的第三句：

```bash
sed -n '5,8p' runs/ch20_coldread/round1/result.md
```

```
3. 完成條件有三項：
   - AC-01～AC-23 全部通過。其中不變條件由程式判，品質條件由評審判，降級情境由前後端整合測試判。
   - EVT-01～EVT-07 照規格埋好，EVT-11 補上 `created_via = nl` 與 `request_id`。
   - 上線後 MET-01～MET-16 算得出來，而且護欄 MET-10 不上升。
```

「AC-01～AC-23 全部通過」是誤讀。AC 是判**每一筆輸出**的條件；模型輸出每次不同，模型層看的是測試集上的通過率，門檻在 Ch 33 才定，不是每條都 100%（Ch 17 的踩雷 4）。照這個誤讀開工的 QA，會把一筆評審判不過的 reply 當成阻擋上線的 bug。

這一處**不在** 20 處清單裡。讀者不覺得自己在猜，所以沒圈出來；它是 PM 讀重述時抓到的。PRD 確實沒寫清楚「做完」是什麼意思：第 5 節只寫「門檻數字一律留給 Ch 33」。PM 在 prd.md 第 5 節補了一段「『做完』的意思」，第二輪的第三句變成：

```bash
sed -n '5p' runs/ch20_coldread/round2/result.md
```

```
3. 做完的條件有三項。第一，第 4 節做得到的檢查要讓違規提案 0 筆到達使用者面前，AC-19～AC-23 的降級情境照規格運作，這部分用整合測試判。第二，模型在測試集上對 AC-01～AC-18 的通過率要達到 Ch 33 的門檻。第三，EVT-01～EVT-07 與 EVT-11 的新屬性要照事件規格送出，MET 才算得出來。
```

系統層（違規 0 筆到達使用者）和模型層（通過率過門檻）分開了。重述對了，PM 才有把握清單以外沒有更大的誤會。讀重述時問自己三件事：做什麼、給誰，和我心裡的一樣嗎？「做完」是誰判、用什麼判？有沒有哪一句**比文件說得更絕對**（「全部」「一律」「0」）？

## 三、20 處分三桶

第一輪列滿了 20 處。PM 把每一處分到三桶之一：

| 桶 | 什麼時候放這裡 | 要寫下什麼 | 第一輪的例子 |
|---|---|---|---|
| **改 PRD** | 答案 PM 現在就知道、或本來就該由 PM 決定，只是沒寫、寫矛盾 | 改哪一節；連帶要改的 AC | 1-01 修改流程、1-02 後端擋不擋設備、1-14 邊界 |
| **待決** | 答案要別人給，或要等資料、等測試 | owner、期限，寫進 prd.md 第 8 節 | 1-07 逾時秒數（後端工程負責人，Ch 33 之後）、1-13 `has_remote_tz` |
| **不做** | PRD 這一層不該回答，或刻意不改 | 理由；交給哪份文件 | 1-15 `cost_usd` 的價目換算（交給 Ch 25）、1-18 不改 B3 |

（1-01～1-20、2-01～2-18 是 cold-read-log.md 給兩輪輸出編的號，只在那份紀錄有效。）

分完以後用腳本數一次，順便核對分桶表的列數和凍結輸出的處數一致（不一致會 exit 1）：

```bash
uv run python scripts/coldread_count.py
```

```
第一輪輸出：必須用猜的地方 20 處（runs/ch20_coldread/round1/result.md）
第二輪輸出：必須用猜的地方 18 處（runs/ch20_coldread/round2/result.md）
第一輪分桶（artifacts/cold-read-log.md，20 列）：改 PRD 13、待決 4、不做 3
  其中「改 PRD」在第二輪：消失 11、仍在 2
第二輪對照（18 列）：新 10、仍在 8
  第二輪分桶：不做 9、待決 5、改 PRD 4
```

第一輪多半是「改 PRD」：13 處是 PM 自己就能回答、只是沒寫下來的事。這是冷讀最直接的價值。

### 1-02：Ch 17 提過的 AC-22

第一輪排第 2 的那一處（`runs/ch20_coldread/round1/result.md` 第 2 列，摘錄）：

> 後端要不要擋「缺設備」和「時區算錯」。PRD 說現在的 schema 做不到，待解問題 1 的期限是「工程開工前」，但目前沒有結論。AC-22 的例子卻正是「要視訊卻提 Taipei」要被後端擋下。

它猜的錯誤實作是：「照 AC-22 字面去做設備檢查，又沒有資料來源，只能猜句子要什麼設備，結果誤擋或漏擋。」這正是 Ch 17 第三節用 `hard_checks` 跑出來的事：同一筆 P03 提案，帶 gold 的 `needs` 回 `missing_equipment`，不帶就回空清單。看 acceptance.md 前後兩版：

```bash
grep -A3 '^### AC-22' artifacts/acceptance-r1.md
grep -A3 '^### AC-22' artifacts/acceptance.md
```

```
### AC-22 後端重驗沒過

- **Given** 模型提了一筆違反 R1–R3、P1、容量的提案（例如 P03 那種：要視訊卻提 Taipei）。
- **Then** 這筆提案不出現在使用者面前；顯示「找不到符合條件的時段」，表單帶入模型解析出的日期與時間；後端呼叫紀錄記下是哪一條檢查沒過。
### AC-22 後端重驗沒過

- **Given** 模型提了一筆違反第 4 節做得到的檢查的提案（例如對 P07 的句子提了和既有預約衝突的 Taipei 12/08 14:00–16:00）。設備不符（P03 那種）v1.0 的後端驗不出來，見 [prd.md](prd.md) 第 4 節。
- **Then** 這筆提案不出現在使用者面前；顯示「找不到符合條件的時段」，不說是哪一條沒過；表單帶入模型解析出的日期與時間（有人數也帶），不帶房間；後端呼叫紀錄記下是哪一條檢查沒過；不送 EVT-02。
```

舊版連自己都矛盾：Given 說「違反 R1–R3、P1、容量」，括號裡的例子卻是設備。新版做了三件事：例子換成後端做得到的 `R1_conflict`（P07）；明寫設備不符 v1.0 驗不出來；把 1-08、1-17 的處理（不說原因、不帶房間、不送 EVT-02）一起寫進 Then。PRD 第 4 節也補了一句：設備與時區那兩列「列為第 8 節待解問題 1。在它有結論之前，v1.0 的後端不檢查設備、不重算時區」，連後果一起寫出來：這兩類錯誤會到達使用者面前，只能靠使用者在提案卡上看出來。

注意 1-02 是「改 PRD」桶，可是待解問題 1（schema 要不要加欄位）**仍然待決**。冷讀不負責回答它，負責的是讓文件不再假裝它已經有答案。

### 三個桶各一例

- **改 PRD，1-01「修改」在哪裡改**：PRD 與 AC-02 說按修改「進入表單」，EVT-04 卻寫「在提案卡上改了一個欄位」。讀者指出的錯誤實作是：改過的預約若記成 `created_via = form`，就會從 MET-01、MET-04、MET-05 消失。這是文件之間的矛盾，答案 PM 知道（表單在提案卡的位置展開、沿用同一個 `request_id`），所以直接改 PRD 第 6 節與 AC-02。
- **待決，1-07 逾時秒數**：PRD 說等 Ch 33 量過正式路徑的 p95 才定，可是 RD 現在就要寫逾時。PM 不能替後端拍一個數字，只能讓 RD 不被卡住：第 6 節補「做成設定值，預設值由後端工程負責人提出、PM 核可」，正式數字留在待解 2，owner 與期限照寫。
- **不做，1-18 B3 的「同時段」**：PRD 的 B3 說「改提可行的房間」，prompt v1 寫的是「改提同時段可行的房間」。讀者猜「重組 prompt 時拿掉『同時段』」，那會讓線上的 prompt 和評測用的那一份不同。PM 決定**不改** prompt v1，也不改 B3，寫進第 8 節的「明確不做」，並指出 AC-04 本來就收追問。這一處在第二輪消失了：「不做」寫清楚了，讀者就不必再猜。

「不做」不是把問題丟掉。沒寫下來的「不做」，讀者會當成「還沒想到」，自己補一個答案；寫下來的「不做」附理由與去處，讀者就知道這裡不歸 PRD 管。

## 四、修 PRD 時守住的線

冷讀列出的地方，不是每一處都能照讀者的意思改。cold-read-log.md 開頭寫了三條線，最重要的是第一條：**B1–B9 一字不改**。prompt v1 在 2026-12-02 依 B1–B9 定版，`runs/analysis_v1` 用的就是它；冷讀後改 B 規則，PRD 就和已經凍結的 prompt 與它的評測對不上。B 規則的問題只能在其他段落補說明（後端、介面、事件），或列待決、明確不做。另外兩條：不改 metrics.md、events.md 的編號與內容（別的章已經引用）；v1.0 不回答「assumptions 要不要顯示給使用者」（等錯誤分析看過模型實際寫了什麼）。

守沒守住，用腳本對三個版本的第 3 節：

```bash
uv run python - <<'EOF'
import re
def brules(path):
    text = open(path, encoding="utf-8").read()
    sec3 = text.split("\n## 3.")[1].split("\n## 4.")[0]
    return [l for l in sec3.splitlines() if re.match(r"\| B[1-9] \|", l)]
r1, r2, now = (brules(f"artifacts/{f}") for f in ("prd-r1.md", "prd-r2.md", "prd.md"))
print("第 3 節的 B 規則：", len(r1), len(r2), len(now), "列")
print("prd-r1 = prd-r2：", r1 == r2, "｜ prd-r2 = prd.md：", r2 == now)
EOF
wc -l artifacts/prd-r1.md artifacts/prd-r2.md
```

```
第 3 節的 B 規則： 9 9 9 列
prd-r1 = prd-r2： True ｜ prd-r2 = prd.md： True
     175 artifacts/prd-r1.md
     236 artifacts/prd-r2.md
     411 total
```

PRD 從 175 行長到 236 行，B 規則一個字沒動。多出來的是 3.1 輸出格式、3.2 正式環境怎麼呼叫模型、3.3 追問之後、第 4 節的邊界與確認時重驗、第 5 節「做完」的意思、第 6 節的修改流程與事件、第 7 節的遮蔽與關閉開關、第 8 節的待解 6～9 與「明確不做」。版本號仍是 v1.0：這些補充的本意是不改變已定的行為，只把原本藏在 PM 腦子裡的決定寫出來。有兩處其實越了線（婉拒卡拿掉「聯絡行政」、呼叫紀錄的「原文」改成遮蔽後），第六節會回頭更正。

冷讀抓到的東西，編號鏈檢查抓不抓得到？把冷讀前的 PRD 與 AC 放回副本，跑 Ch 16 的 `trace.py chain`：

```bash
W=/tmp/aipm/ch20
rm -rf $W/r1 && mkdir -p $W/r1 && cp -R artifacts $W/r1/
cp artifacts/prd-r1.md $W/r1/artifacts/prd.md
cp artifacts/acceptance-r1.md $W/r1/artifacts/acceptance.md
uv run python scripts/trace.py chain --artifacts $W/r1/artifacts | tail -1
uv run python scripts/trace.py chain | tail -1
```

```
總計：OK 51、FAIL 0
總計：OK 51、FAIL 0
```

冷讀前後都是全綠。`chain` 管的是編號對不對得上，冷讀管的是讀的人會不會做出你要的東西。AC-22 的例子、修改流程的矛盾、「做完」的誤讀，編號都對，腳本一個也看不到。兩種檢查互補，誰也不能代替誰。

## 五、第二輪：修補在邊上長出新問題

第一輪處理完，用同一份任務文字、全新 context 再冷讀一次（第二輪讀的是 prd-r2.md 與改過四處的 acceptance.md）。第三節 `coldread_count.py` 輸出的後四行就是兩輪的比較：

- 第一輪「改 PRD」的 13 處，第二輪**消失 11、仍在 2**。
- 第二輪 18 處裡，**新 10、仍在 8**。

仍在的兩處「改 PRD」都有原因。1-04 → 2-01：PRD 改成「`booking_v1.md` 逐字使用」以後，問題從「怎麼重組 prompt」變成「把檔案給我」；這是冷讀設定造成的，真正的 RD 拿得到 repo。1-05 → 2-04：PM 補 3.3 時寫了「上一輪的 question」，讀者問第 3 輪要不要帶第 1 輪的問答。PM 用三個字製造了一個新缺口。

新出現的 10 處，多數長在第一輪的修補旁邊：

| 第一輪補了什麼 | 第二輪冒出的問題（`round2/result.md`，摘錄） |
|---|---|
| 追問最多 3 輪 | 2-05：「第 3 輪仍是 `clarify` 時不顯示追問。我要猜：畫面上顯示什麼文字；要不要送 EVT-02」 |
| 提案卡的人數欄留空、必填 | 2-06：「使用者把它填上，算不算修改：要不要送 EVT-04 `field = attendees`」 |
| 送出前遮蔽與關閉開關是試點前提 | 2-13：「租戶關閉開關是試點前提，但沒有規格：放在哪裡、誰能操作」 |

每補一個決定，它的邊上就長出下一層問題。這不代表第一輪補錯了：2-06 牽動 MET-03（句子沒講人數的提案，填了人數算不算「首次接受」），這是第一輪之前根本看不到的問題。

再看第二輪的分桶：**不做 9、待決 5、改 PRD 4**。「不做」變成最大的一桶，而且全部是「PRD 不寫，交給 Ch 25 工程交付文件」：錯誤訊息表（2-09）、呼叫紀錄的欄位與失敗代碼（2-15）、讚與倒讚放在哪些卡片（2-18）。問題的高度往下移了：第一輪問「要做什麼」（PRD 和事件規格互相矛盾、後端該不該擋），第二輪問「細節怎麼做」。這是 PRD 該停手、交給下一份文件的訊號，不是 PRD 寫得不夠細。

「待決」則會一直在。1-07、1-10、1-12、1-13 第一輪就決定等別人回答，第二輪照樣被問到（2-12、2-11、2-14、2-07）。冷讀能確認它們被寫下來、有 owner 與期限，不能讓它們消失。

**「20 處變 18 處」不能讀成缺口變少。**任務文字限制最多 20 處，第一輪剛好列滿，表示第一輪可能還有沒列出來的。比的是內容與高度，不是處數。

## 六、PM 自己下錯的兩個決定

冷讀找的是文件的洞，可是分桶是人做的，人也會錯。第二輪之後，PM 回頭檢查自己第一輪的決定，更正了兩處。

**1-20：把一個存在的設定當成不存在。**讀者在第一輪問：「『租戶設了行政窗口』這個設定存在嗎？存在哪裡？聯絡行政的按鈕要導到哪裡？」PM 以為不存在，在 prd-r2.md 的「明確不做」寫了「租戶設定裡沒有行政窗口這個欄位，v1.0 只給改用表單」。答案其實就在四份文件之一：events.md 的 EVT-06 寫明「租戶設定了行政窗口時多一個『聯絡行政』」。模擬試點資料裡也有（`pilot_events` 是**合成**的 2027-01 試點事件，見 [data/README.md](./lab/data/README.md)）：

```bash
sqlite3 data/events.db "SELECT json_extract(props,'$.fallback_offered'), COUNT(*) FROM pilot_events WHERE name='nl_declined_shown' GROUP BY 1;"
```

```
["form","contact_admin"]|40
["form"]|11
```

PRD 改回原本的寫法，`fallback_offered` 照實際顯示的按鈕送。最值得記住的是：**1-20 在第二輪「消失」了**，因為第二輪讀的版本寫了「不做」，讀者沒理由再問。消失的意思是「讀者不用再猜」，不是「答案是對的」。改回之後，「設定放在哪、按鈕導去哪」這個問題會回來，交給 Ch 25。

**1-10：用 PRD 偷改上游的決定。**1-10 第一輪分在「待決」桶（期間長度列為待解 6），可是 PM 處理時順手替其中一個子問題寫了答案，在資料段落補了「呼叫紀錄存的『原文』是遮蔽之後、實際送給模型的那句話」（prd-r2.md 第 7 節）。這和讀者在 1-10「我會怎麼猜」那一欄寫的「呼叫紀錄存遮蔽後的文字」方向相同。聽起來合理，但這改動了 Ch 10 的資料分級（[data-classification.md](./lab/artifacts/data-classification.md) 只寫「原句」）；這件事牽涉資料負責人，不該由 PRD 單方面決定，第二輪之後改列待解 11，owner 資料負責人＋PM。冷讀問的問題，答案可能不在 PRD 的權責裡；這時連一個子問題都不該直接寫進 PRD，整處留在「待決」。

PM 補 3 輪上限時，也拿模擬資料核對過它不和事件規格衝突：

```bash
sqlite3 data/events.db "SELECT json_extract(props,'$.action'), COUNT(*) FROM pilot_events WHERE name='nl_response_shown' AND json_extract(props,'$.turn')=3 GROUP BY 1;"
```

```
decline|1
propose|11
```

第 3 輪顯示出來的回應沒有 `clarify`，和「第 3 輪還是 clarify 就不顯示」一致。這只證明合成資料不矛盾，證明不了真實使用者三輪就夠：PRD 寫明 3 輪是 PM 的假設，試點時用 MET-05 檢查。

這兩處更正以及第二輪的處理，**都沒有再冷讀**。cold-read-log.md 照實寫了：Ch 25 交付文件寫完新段落時會再冷讀一次，那時一起驗。

## 底層機制：為什麼全新 context 找得到洞，又找不到哪些

寫 PRD 的人讀自己的文件，是在讀「文件＋腦中的上下文」。缺的字被上下文補上，所以讀不出缺。冷讀把上下文拿掉，讀者手上只有文件，每個缺口都得用猜的填；任務文字再逼它把猜的過程寫出來。三個輸出各抓一種錯：

```
  三句話重述         → 讀者不知道自己錯了的誤讀（「AC 全部通過」）
  必須用猜的地方     → 讀者知道自己不確定的地方（1-01～1-20）
  可能的錯誤實作     → 把缺口換成代價，PM 才排得出先修哪個
```

洞多半不在單一文件裡，而在文件之間。數一下兩輪的「位置」欄引用了幾份文件：

```bash
uv run python - <<'EOF'
import re
for r in ("round1", "round2"):
    rows = [l for l in open(f"runs/ch20_coldread/{r}/result.md", encoding="utf-8")
            if re.match(r"\| \d+ \|", l)]
    multi = 0
    for l in rows:
        where = l.split("|")[2]
        files = {f for f in ("prd", "acceptance", "metrics", "events") if f + ".md" in where}
        multi += len(files) >= 2
    print(r, "共", len(rows), "處；位置跨兩份以上文件的", multi, "處")
EOF
```

```
round1 共 20 處；位置跨兩份以上文件的 14 處
round2 共 18 處；位置跨兩份以上文件的 13 處
```

20 處裡有 14 處要同時讀兩份以上才看得出來（PRD 對 EVT-04、AC-22 對 PRD 第 4 節……）。這是冷讀要給**整包**、而不是一份一份讀的原因：分開冷讀 PRD 和事件規格，兩份各自通順，矛盾就看不見。

它找不到的：

- **大家都以為理所當然、其實錯了的事**：讀者和作者同一系列模型，盲點可能重疊；而且讀者只能檢查文件內部一不一致，檢查不了文件和現實一不一致。
- **只給四份檔造成的假問題**：2-01（拿不到 prompt 檔）、2-03（拿不到 `deid.py`）在真實情境會變成「去哪裡找」。刻意只給四份，是要測 PRD 包本身夠不夠，代價是清單裡混進這類項目，PM 要認得出來。
- **它實際讀了什麼**：`--output-format json` 只給最後結果，看不到工具呼叫；`--tools Read` 限制的是能用哪些工具，這次沒有另外限制 Read 能讀的路徑。「它只讀了這四份」是由任務文字與乾淨的工作目錄保證的，沒有被觀測；要觀測，得用 `--output-format stream-json --verbose` 重跑。
- **隨機性**：每一輪都只有一個樣本。同一份文件再冷讀一次，列出的地方會不一樣（Ch 7 看過同一句話重跑五次的差異）。兩輪的差有一部分是隨機的。

## 對比與取捨

| 做法 | 抓得到什麼 | 抓不到什麼 | 成本 |
|---|---|---|---|
| PM 自己重讀 | 錯字、編號 | 被自己的上下文補上的洞 | 低 |
| `trace.py chain` | 編號鏈斷掉 | 編號對、內容錯（AC-22 舊例子全綠） | 幾乎 0 |
| 請同事讀 | 和你背景不同的盲點 | 同事和你開過同樣的會，也帶著上下文 | 一兩小時人力，排得到時間才有 |
| **全新 context 的 Claude 冷讀（本章）** | 文件內與文件間的缺口、矛盾、誤讀 | 和作者共有的盲點；文件與現實不符 | 一輪約兩分鐘、等值約半美元 |
| clarify 式一問一答（ai_bdd Ch 18） | 少數高影響的問題，答案當場寫回 | 要有人當場回答；一次最多 5 題 | 需要 PM 同步參與 |
| RD 開工後才發現 | 全部，而且是真的 | — | 重做與延期 |

為什麼不讓冷讀的 Claude 直接改 PRD？因為分桶是 PM 的判斷：1-02 要不要後端擋設備、1-10 該不該由 PRD 決定，這些是取捨，不是補字。讓讀者改，它會照自己的猜測補（1-18 它猜的是「拿掉同時段」），也就把錯誤實作直接寫進了規格。

為什麼不改用「請幫我審這份 PRD 的品質」？那會換來文筆與結構的意見。「三句話重述＋必須用猜的地方」把讀者放在**要照它開工**的位置，問題自然落在實作與驗收上。

## 踩雷集錦

1. **跳過重述，直接看清單**：「AC 全部通過才算做完」不在 20 處裡，因為讀者不覺得自己在猜。重述要先讀，而且要和自己心裡的版本逐句比。
2. **在有上下文的地方冷讀**：在同一個對話、或放了上游產物的專案裡請它「假裝沒看過」，它還是看過。工作目錄（或 claude.ai 的對話）裡只放要測的那幾份檔。
3. **把「第二輪消失」當成「答案正確」**：1-20 消失，是因為 PRD 寫了一個錯的「不做」。消失只代表讀者不用再猜。
4. **用 PRD 改別人的決定**：1-10 分在「待決」，PM 卻在 PRD 裡把呼叫紀錄定成存遮蔽後的版本，改動了 Ch 10 的資料分級。答案不在 PM 權責內的，進「待決」並寫 owner，也不要在 PRD 裡先寫一個答案。
5. **冷讀後順手改已凍結的規則**：讀者的建議（1-18 拿掉「同時段」）可能很合理，但 B 規則已經被 prompt v1 與評測釘住。改了，PRD 就和已經跑過的評測對不上。要改，等下一版 prompt 一起改，並重跑評測。
6. **比處數不比內容**：第一輪碰到 20 處上限，「20 變 18」說明不了缺口變少。比的是消失了哪些、新出現的長在哪裡、問題的高度。

## 進階：再往深一層

- **每一輪跑多次，看穩定出現的**。一輪一個樣本，分不出哪些是文件真的有洞、哪些是這次碰巧想到。同一份文件跑三到五次，每次都出現的優先處理；這和 Ch 7 用重跑處理非確定性是同一個做法。本課沒有這樣做，成本是每輪乘以次數。
- **Claude Code 的 subagent 也能當冷讀者**。子代理有自己的 context，適合當「沒有上下文的讀者」（延伸閱讀第二條）。本課用 `claude -p` 加乾淨的工作目錄，是為了把輸入、指令與輸出凍結下來；subagent 的做法本課沒有實測。
- **把冷讀當成交接前的固定一站**。[Ch 21](./21-workflow-to-skills.md) 的階段合約會把它列為一站：輸入是 PRD 包副本，唯一輸出是冷讀紀錄，檢查是 `coldread_count.py` 與「每一處都有桶、待決都有 owner」；pm-prd skill 的冷讀段落就是本章的方法。[Ch 25](./25-engineering-handoff.md) 會對交付文件的新段落再冷讀一次，那一次抓到一個 PM 自己寫錯的真錯：照原文實作，模型會看不到正在進行中的那一筆預約。
- **2-14 留下的問題**。第二輪問到「提案卡要不要逐條顯示 `assumptions`」，PM 刻意不在 v1.0 回答，owner PM、期限是錯誤分析之後：要先看模型實際在 assumptions 裡寫了什麼。[Ch 29](./29-failure-taxonomy-criteria.md) 會回答它。
- **標準提問清單**。Amazon 的 PR/FAQ 範本附了一份標準 FAQ（延伸閱讀第一條），可以拿來對照冷讀任務文字，看還有哪些角度沒問到。

## 動手練習

1. **自己分桶**：打開 `runs/ch20_coldread/round2/result.md`，讀第 9、10、15 列（確認時重驗失敗顯示什麼、`reply` 和 `question` 顯示哪個、呼叫紀錄的欄位）。先不看 cold-read-log.md，替每一處決定桶，寫一句理由；再對照 cold-read-log.md 的 2-09、2-10、2-15。
2. **你會不會也誤讀**：只讀 [prd-r1.md](./lab/artifacts/prd-r1.md) 第 5 節與 [acceptance-r1.md](./lab/artifacts/acceptance-r1.md) 的總表，自己寫三句話重述。你的第三句怎麼寫「做完」？再讀 prd-r2.md 第 5 節新增的那一段，看它排除了哪一種讀法。
3. **找 PM 寫出的新缺口**：2-04 是 PM 補 3.3 時用「上一輪」三個字製造的。讀現在 prd.md 的 3.3 與第 6 節「修改」之後那一段，找一處你照文件開工時仍要猜的地方，寫成冷讀輸出的一列（位置、必須猜什麼、我會怎麼猜、可能的錯誤實作），再決定它進哪一桶。
4. **第三輪（選做，會呼叫模型）**：作者在第二輪之後沒有再冷讀。在 lab 底下把現在的 PRD 包（PRD 只給第 1–9 節，第 10 節修訂紀錄記的是 Ch 29 之後的事）放進乾淨的目錄，用同一份任務文字跑一輪。你得到的清單一定和凍結的不同，這是正常的；比的是 2-xx 裡哪些消失、哪些還在。

```bash
LAB=$(pwd); W=/tmp/aipm/ch20
mkdir -p $W/round3
sed '/^## 10\./,$d' artifacts/prd.md > $W/round3/prd.md
cp artifacts/acceptance.md artifacts/metrics.md artifacts/events.md $W/round3/
cd $W/round3 && claude -p "$(cat $LAB/runs/ch20_coldread/round2/prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json --tools Read --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json
```

<details>
<summary>練習 1 的提示</summary>

三處 cold-read-log.md 都放在「不做」，處理欄寫「交給 Ch 25」。判斷的問題是：答案要不要 PM 做取捨？2-09 的方向（使用者自己填錯的欄位標在欄位上，系統原因沿用「這段剛被訂走」）PM 給得出來，但完整的錯誤訊息表是交付文件的工作；2-15 的欄位清單牽動待解 9（MET-08 要不要補失敗呼叫的成本），PRD 只把「要不要補」列為待決，欄位由交付文件定。如果你把 2-09 放進「改 PRD」，也說得通，只是 PRD 會越寫越像交付文件。

</details>

## 本章重點整理

- 冷讀：全新 context 的讀者只拿到 PRD 包，先三句話重述，再列「必須用猜的地方」與猜錯的錯誤實作。重述抓讀者自己不知道的誤讀，清單抓讀者知道的不確定。
- 每一處分三桶：改 PRD（PM 知道答案、只是沒寫）、待決（owner＋期限）、明確不做（理由＋去處）。寫下來的「不做」讓讀者停止猜測。
- 已凍結的規則（B1–B9）不隨冷讀改字，只在其他段落補說明；用腳本確認它一字未動。冷讀紀錄要釘住每輪讀的版本。
- `trace.py chain` 在冷讀前後都全綠：編號檢查和冷讀互補，抓不到彼此的東西。
- 第二輪的新問題多半長在第一輪修補的旁邊；「不做（交給工程交付文件）」成為最大一桶時，是 PRD 該停手的訊號。
- 「第二輪消失」不等於「答案正確」：PM 第一輪的兩個決定是錯的（1-20、1-10），一個在讀者眼裡消失了。
- 處數有上限時不能比處數；冷讀者和作者可能共有盲點；每輪只有一個樣本。

## 自我檢核

- [ ] 不看本章，說出冷讀任務文字裡「只有在沒有它就做不下去時才算一個問題」這句在擋什麼。拿掉它，第一輪的清單最可能被什麼塞滿？
- [ ] 第一輪重述的第三句錯在哪？為什麼它不在 20 處清單裡？
- [ ] AC-22 的舊例子為什麼不成立？用 Ch 17 的 `hard_checks` 實驗說明，並說出新例子為什麼成立。
- [ ] 1-18 和 1-20 都在「不做」桶，第二輪都消失了。哪一個的消失是好消息、哪一個不是？
- [ ] 1-10 已經分在「待決」，PM 補進 PRD 第 7 節的那一句錯在哪？換成你手上的文件，有沒有哪個「補充」其實改動了別人的決定？
- [ ] 第二輪的「不做」9 處多半交給工程交付文件。為什麼這是停手的訊號，而不是 PRD 寫得不夠？
- [ ] 同事說「冷讀出來 20 處變 18 處，PRD 只進步了一點點」。你怎麼回？

## 延伸閱讀

- **[Working Backwards PR/FAQ Instructions & Template](https://workingbackwards.com/resources/working-backwards-pr-faq/)** — Colin Bryar、Bill Carr，作者網站（持續更新）
  - **讀哪裡**：「The PR/FAQ Review/Meeting」、「Appendix 1: Watch Outs & Common Mistakes」、「Appendix 2: Standard Frequently Asked Questions」
  - **學到什麼**：PR/FAQ 要求寫的人先回答別人會問的問題；Appendix 2 的標準問題可以拿來當冷讀的提問清單，補本章任務文字沒問到的角度
  - **前提知識**：無
- **[Create custom subagents](https://code.claude.com/docs/en/sub-agents)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：「Work with subagents」的「Manage subagent context」與「Choose between subagents and main conversation」
  - **學到什麼**：子代理有獨立的 context，是在 Claude Code 裡找一個「沒有上下文的讀者」的另一種做法；對照本章用 `claude -p`＋乾淨工作目錄、為了凍結輸入輸出的選擇
  - **前提知識**：會用 Claude Code
- **[Specification by Example](https://www.manning.com/books/specification-by-example)** — Gojko Adzic，Manning（2011）
  - **讀哪裡**：第 6 章 Specifying collaboratively、第 8 章 Refining the specification（章名取自[試讀 PDF 的目錄](https://manning-content.s3.amazonaws.com/download/0/e31349c-e7f9-457d-834d-3a29e71e9136/adzic_ch01.pdf)）
  - **學到什麼**：依章名，第 6 章談不同角色一起寫規格、第 8 章談怎麼精煉規格；冷讀可以看成「一位 PM＋一位沒有上下文的讀者」的縮小版，分桶後的修改就是精煉
  - **前提知識**：知道什麼是驗收測試
- **[Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)** — Michael Nygard，Cognitect 部落格（2011）
  - **讀哪裡**：全文，重點是 Context、Decision、Status、Consequences 四欄與文末的 Experience Report
  - **學到什麼**：「明確不做」的每一條都該像一筆決策紀錄：寫理由與後果（1-18 不改 B3 的後果是 AC-04 收追問）；1-20 的更正就是一次 Status 變更，要留下紀錄而不是悄悄改掉
  - **前提知識**：無

冷讀、分桶、再冷讀，這一串我們做了兩輪，每輪都是同一份任務文字、同一組旗標、同一支計數腳本。前面各章也一樣：去識別、整理回饋、起草 PRD，每次都在重打同樣的指示。下一章把這些重複的工作流收成 Claude 會自己叫用的 skill，並測它該觸發時有沒有觸發。

→ [Ch 21 — 從工作流到 Skill](./21-workflow-to-skills.md)
