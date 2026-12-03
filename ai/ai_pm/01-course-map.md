# Ch 1 — 全貌：AI PM 的分工、產物鏈與 50 單元對照表

> **目標**：說得出這門課要交出的十段產物，以及把它們串起來的編號鏈（FB → … → EV）；會用本章附錄的 50 單元對照表，替任何一個 PM 主題找到 repo 既有的章節和本課的章節；知道「人負責目標、取捨與驗收；AI 負責研究、草稿與產出」落在每一段是什麼意思；在讀第一個方法之前，先知道全課的結論，以及盤點既有教材時修掉了哪些錯。

> **環境**：概念章。macOS 26（Apple Silicon，Darwin 25.6.0），uv 0.13.1，Python 3.12.15；指令在 `ai/ai_pm/lab/` 底下執行，只讀檔案，會寫檔的只有第二節的對照組，寫到暫存目錄 `W=/tmp/aipm/ch01`。本章**沒有任何模型呼叫**；引用的結論來自 `lab/artifacts/` 的判定檔與 [KEY_NUMBERS.md](./lab/KEY_NUMBERS.md)，盤點數字與外部課程資訊來自 [lab/facts/course-audit.md](./lab/facts/course-audit.md)。覆蓋判斷來自 2026-12-02 對這個 repo 的盤點；外部課程以同一天讀到的課程頁為準。

## 為什麼需要這個？

你是一套會議室預約 SaaS（本課稱「預約系統」，虛構）的 PM。業務轉來一句話：「好幾個客戶說，想直接打一句『明天下午三點找間六人的房間』就訂好。下一季能做嗎？」

這個問題的答案不是「能」或「不能」，而是一疊文件。客服主管會問「你說客戶常抱怨，是哪幾則回饋？」；工程主管會問「模型做不做得到、一次多少錢、能把什麼資料送出去？」；財務會問「回不回本？」；最後有人要簽字：「上線，還是不上線？」每一份文件都會被追問出處，而 Claude 可以幫你寫其中很多份的草稿。

這門課的 46 個檔就是那一疊文件的做法。它很長，所以先給一張地圖。本章交出五樣東西：外部課程與本課的關係、50 個單元對應到 repo 哪些既有章節的對照表、一條把所有產物串起來的編號鏈、全課的結論（先講）、以及盤點既有教材時順手修掉的錯誤清單。

## 先建立直覺：重測一個鄉鎮的地形圖

縣政府要替一個鄉鎮重測地形圖，委託一家測量公司。分工大概是這樣：

- **委託方**決定這張圖拿來做什麼（例如防洪規劃）、精度要多高、預算內先測哪幾區、交件時怎麼驗收（抽幾個點回去複測）。
- **測量員與繪圖員**帶儀器量點、把點連成等高線、畫出圖稿。
- **每一個量測點都有編號**。圖上任何一條等高線，都追得到外業手簿裡的哪幾個點；幾個控制點把整張圖釘在同一個座標系上。
- **開工前先盤點舊圖**：有的區塊舊圖可靠，核對幾個控制點就能沿用；有的只有草圖，要補測；有一區是空白。沒有任何一區能把舊圖原封不動交出去，因為舊圖當初是為了別的用途畫的。
- **測的過程發現舊圖畫錯**，順手改掉，並在圖邊註明日期與依據。

```
  重測地形圖                                   這門課
  ──────────                                   ──────
  委託方：用途、精度、先測哪、怎麼驗收   ──▶   PM（人）：目標、取捨、驗收
  測量員與繪圖員：量點、連線、出圖稿     ──▶   Claude：研究、草稿、產出
  點號與外業手簿，圖上每條線追得到點     ──▶   編號鏈：FB-01 … GATE-01 … EV-01
  舊圖盤點：可靠沿用／草圖補測／空白     ──▶   50 單元：強（橋接）／弱（新寫）／缺
  圖邊註記：哪裡改了、哪天、依據什麼     ──▶   既有課程修正紀錄 fix-log.md
```

這個類比在三個地方會失準：

1. **同一個點重測，讀數差在儀器誤差內；同一份指示交給 Claude 重跑，草稿可能整段不同。** 所以這門課不靠「再量一次」，而是把作者那一次的輸出凍結在 `lab/runs/`，用確定性腳本從凍結檔算數字。你自己重跑會得到不同的草稿，比的是方法。
2. **測量員不會替委託方決定多測一區；Claude 會。** [ai_bdd Ch 12](../ai_bdd/12-spec-kit-1x.md) 的「四、跑一次 /speckit-specify，再畫產物地圖」實測過：84 個字的描述長成 16 條功能需求，其中 FR-008 是描述裡沒有的，另外還多了一條描述裡沒有的成功標準 SC-005（1 秒內回應）。所以「取捨」不能讓它默默發生，要寫下來、能被檢查。
3. **地形不會因為被測量而改變，使用者會。** 功能上線後，使用者的行為會跟著變；驗收不是交件那一次，還有上線後的觀測（Ch 33）。

> 這一節的機制在 [ai_bdd Ch 1](../ai_bdd/01-course-map.md) 的「進階：這份對照表是怎麼做出來的」與 [ai_bdd Ch 2](../ai_bdd/02-vibe-coding-vs-engineering.md) 的「AI coding 的五種模式：各自交出什麼、人還握著什麼」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：PM 的每一份產出，人和 AI 各負責哪一半，以及盤點本身怎麼避免自己騙自己。

ai_bdd Ch 1 用五個 agent 平行搜尋 repo、固定紀錄格式、人工抽查，做出 55 單元的對照表；本課的盤點多了兩道關：逐字核對引文、對抗式審查「完整」的判定（第二節）。ai_bdd Ch 2 比較五種 AI coding 模式下人還握著什麼，對象是程式碼；本課換成 PM 的文件：回饋整理、PRD、評測、上線判定。

## 一、外部課程、50 個單元與重排的理由

章節順序對標 AI郵報 academy 的「Skill Shot 28｜AI PM 即戰力：從需求分析、PRD 到產品驗證，十大 Claude Skill 全流程實戰！」（講師 Philo；VOD，13 支影片、75 單元、約 4.5 小時；課程頁標示 2026-12-21 上線）。我們讀得到的只有課程頁：13 章的標題與每章一句簡介。75 個單元的標題、教材與它的十大 Skill 都看不到。課程頁網址當時沒有保存，之後也沒找回，所以以上資訊只是作者 2026-12-02 的閱讀紀錄（[lab/facts/course-audit.md](./lab/facts/course-audit.md) 第一節），不是能點開核對的第一手來源。

所以有三件事要說清楚：

- **本課所有內容都是原創的**，是針對這個 repo 的案例與教材寫的；不聲稱重現那門課，也不重建它的十大 Skill。本課的 11 個 `pm-*` skill（Ch 21 起把方法收成 skill）是我們自己的切法；我們看不到它的十個是什麼，也沒有去對應。
- **50 個單元是我們從 13 章的簡介自己拆出來的**，不是它的 75 個單元。附錄表的單元編號（P-1、1-1…B-2）也是我們給的。
- **13 章在附錄裡只用代號表示**（P＝先修、1～10＝01～10 章、A＝選修 A、B＝選修 B），章名以課程頁原文為準。本課的章節裡，只有這一章提到那門課。

「十段產物」指的就是它 01～10 的順序，每段交出一類東西。本課把它們收成 Part 1～8：

| 段 | 交出什麼 | 本課 |
|---|---|---|
| 01 | 有出處的主題表、一頁需求 | Part 1（Ch 4–6；交給 Claude 之前的去識別在 Ch 3） |
| 02 | 能力地圖、文字型 PoC、成本、資料分級、可行性判定 | Part 2（Ch 7–11） |
| 03 | 洞察卡、問題陳述、三方案、排序、驗證計畫 | Part 3（Ch 12–15） |
| 04 | PRD、驗收情境、指標字典、事件規格、冷讀紀錄 | Part 4（Ch 16–20） |
| 05 | `pm-*` skills、執行紀錄與版本 | Part 5（Ch 21–22） |
| 06、07 | 原型、分享與設計回饋、交付文件、商業提案、試點計畫 | Part 6（Ch 23–27） |
| 08、09 | 錯誤分析、失敗分類與判準、測試集、評審校準、版本比較、上線判定 | Part 7（Ch 28–33） |
| 10 | 一頁產品案例、證據索引、展示稿 | Part 8（Ch 34–35） |

先修對應 Part 0（Ch 0–3：環境、案例與資料、去識別），選修 A、B 對應 Part 9（Ch 36–39）。

**為什麼重排 repo 既有的教材，而不是從零寫？** 這個 repo 已經有很多和 AI 產品有關的課，但每一門是從工程師的問題出發：怎麼讓 agent 做對事、怎麼測、怎麼上線。PM 的問題順序不一樣：先問使用者要什麼，再問做不做得到、值不值得，最後才問怎麼驗。照 PM 的順序把既有章節排一遍，缺口才看得出來；看得出來的缺口，就是本課要新寫的部分。本課的檔案組成：

```bash
# 在 ai/ai_pm/lab/ 底下
ls .. | awk '/^[0-9][0-9]-/{c++} /^practice-/{p++} /^final-project-/{f++} END{print "章 " c "、練習 " p "、Final " f "，合計 " c+p+f}'
```

```
章 40、練習 5、Final 1，合計 46
```

40 章裡，Ch 1 是本章這張地圖，沒有對應單元；其餘 39 章對到 50 個單元（附錄），練習與 Final 各對一個或幾個 Part。

## 二、盤點：強、弱、缺，為什麼 0 完整

盤點在 2026-12-02 做，流程是這樣（數字由作者用腳本從盤點的工作紀錄算出，凍結在 [lab/facts/course-audit.md](./lab/facts/course-audit.md) 第二節；工作紀錄本身沒有放進 repo）：

1. **8 個 reader agent 分頭讀**：AI 應用、harness、pstack、ai_bdd、SDD 各一個，產業分析、學習法與 AI 資安一個，分潤、n8n、Firebase 與資料庫一個，再一個掃全 repo。判定裡出現的課程共 24 門。
2. **每個 reader 對每個單元下判定**：完整、部分或沒有，並附上「涵蓋了什麼、缺什麼」與逐字引文（檔案、段落標題、行號、原句）。50 個單元共 **259 條判定**、附 **696 條引文**。
3. **引文全部用 grep 回原檔逐字比對**：696 條都找得到，可疑 0 條。這一步擋的是 reader 憑印象寫一句「Ch X 有講」。
4. **對抗式審查**：reader 判「完整」的有 3 條，另一個 agent 被要求「拿不準就降級」，3 條全部降成部分。
5. **再分級**：把「部分」依深度分成強（機制已教過，本課用橋接段連回去、只寫缺口）與弱（只碰到一部分，本課新寫），加上沒有任何章節涵蓋的缺。

結果：**完整 0、部分 49、沒有 1**；部分再分成**強 26、弱 23**，沒有的那 1 個是缺（A-1 介面設計基本規則）。強的 26 個在本課的處理方式都是「橋接」，弱與缺的 24 個都是「新寫」。

**為什麼一個「完整」都沒有？** 看被降級的那 3 條就知道標準在哪裡。兩條是 4-2 驗收情境（SDD 與 ai_bdd），一條是 8-4 測試集（AI 應用）。審查者對 SDD 那一條的理由（全文在 [lab/facts/course-audit.md](./lab/facts/course-audit.md) 第二節，中段略）：

> 第 10 章與練習 B 完整教會 Given/When/Then 驗收情境的寫法（含失敗路徑、Then 須可斷言、附參考解答），PM 不寫程式也能照做。但所有範例都是確定性系統（ATM、購物車、登入）……沒有示範 AI 功能輸出每次不同時 Then 該怎麼寫；4-2 屬 AI PRD 單元，無法確認足以涵蓋，故降為 partial。

所以「完整」的標準是：**讀完既有章節，就能替一個 AI 功能交出這個單元的 PM 產物**。repo 的教材多半教對了機制，但例子是確定性系統、讀者是工程師；換成輸出每次不同的 AI 功能、換成要對主管與財務負責的 PM，總有一段要補。這也是附錄裡「強」的意思：不是不用讀本課的對應章，而是本課那章只寫缺口，機制請回既有章節讀。

附錄的表可以自己驗：腳本讀本章，數強弱缺，並確認每一條 repo 連結都指到存在的檔案。再做一個對照組：把其中一個檔名改錯一個字母，看腳本抓不抓得到。

```bash
# 在 ai/ai_pm/lab/ 底下
W=/tmp/aipm/ch01; mkdir -p $W
cat > $W/check_map.py <<'EOF'
import collections, pathlib, re, sys
chapter, base = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [l for l in chapter.read_text(encoding="utf-8").splitlines() if re.match(r"\| (P|\d+|A|B)-\d+ \|", l)]
cov = collections.Counter(l.split("|")[4].strip() for l in rows)
links = [h for l in rows for h in re.findall(r"\]\(([^)]+)\)", l.split("|")[3])]
missing = [h for h in links if not (base / h).exists()]
print(f"單元 {len(rows)}｜強 {cov['強']}、弱 {cov['弱']}、缺 {cov['缺']}")
print(f"repo 既有教材連結 {len(links)} 條、不重複檔案 {len(set(links))} 個｜找不到 {len(missing)} 條")
for h in missing: print("  找不到：", h)
EOF
uv run python $W/check_map.py ../01-course-map.md ..
sed 's#03-claude-app.md#03-claude-apps.md#' ../01-course-map.md > $W/broken.md   # 對照組：改錯一個檔名
uv run python $W/check_map.py $W/broken.md ..
```

```
單元 50｜強 26、弱 23、缺 1
repo 既有教材連結 116 條、不重複檔案 68 個｜找不到 0 條
單元 50｜強 26、弱 23、缺 1
repo 既有教材連結 116 條、不重複檔案 68 個｜找不到 3 條
  找不到： ../ai_applications/03-claude-apps.md
  找不到： ../ai_applications/03-claude-apps.md
  找不到： ../ai_applications/03-claude-apps.md
```

對照組的三條「找不到」都來自同一個改錯的檔名，第一次執行的 0 條才有意義：一支從來沒有報過錯的檢查，你不知道它是不是根本沒在檢查。這個「先證明腳本抓得到錯」的做法，Ch 5 會用在核對主題表的 `trace.py cite` 上。

這個盤點有三個限制，用表時要記得：

- **我們只讀得到 13 章的簡介**。「強」是相對於我們拆出來的 50 個單元，不代表涵蓋了那門課實際教的內容。
- **強與弱的界線是判斷，不是測量**。審查只針對「完整」，「強」與「弱」之間沒有第二個 agent 複核。
- **這是 2026-12-02 的快照**。盤點時 reader 為每個單元挑的「最佳連結」共 125 條（檔案＋段落標題），本章寫作時用腳本重新核對過，檔案與標題都還在；附錄每格只列前兩三個檔案。repo 會長，表不會自己更新。

## 三、十段產物與編號鏈

十段產物不是十份互不相干的文件。每一份都引用前一份的編號，上游改了，下游指不到就會被腳本抓出來：

```
  FB-01 回饋 ──▶ INS-01 洞察 ──▶ PRB-01 問題陳述 ──▶ OPT-A/B/C 方案 ──▶ REQ-01 需求    Part 1、3
    ──▶ AC-01 驗收情境 ──▶ MET-01 指標 ◀──▶ EVT-01 事件                              Part 4
    ──▶ FM-01 失敗類別 ──▶ CR-D1／CR-J1 判準 ──▶ TC-001 測試題 ──▶ GATE-01 上線門檻   Part 7
        （CR-D 是程式檢查，CR-J 是評審判斷）
    ──▶ C1 案例宣稱 ◀──▶ EV-01 證據索引                                               Part 8

  誰檢查哪一環：
    FB → 主題表（Ch 4 的 TH）與 INS              trace.py cite
    PRB／INS／OPT → REQ → AC → MET／EVT          trace.py chain
    MET ↔ EVT                                    trace.py metrics
    FM × 情境的覆蓋矩陣（TC 題組）               testset_stats.py
    GATE 判定前的前提                            gate_check.py
    C ↔ EV                                       trace.py evidence
```

幾個讀法：

- **箭頭是「引用」**。REQ-01 的那一列寫著它來自哪個 PRB、哪張 INS、哪個 OPT；AC-01 寫著它驗哪條 REQ。少寫一個，下游就是孤兒。
- **雙向箭頭是「互相指得到」**。MET 列了哪個 EVT，那個 EVT 的「對應指標」也要回指這個 MET，反過來也一樣（`trace.py metrics` 兩個方向都查）；每條 C 要有 EV 支持，每條 EV 要寫明它支持哪條 C。
- **Part 2、5、6 的產物不在主鏈上**（有些有局部編號，例如交付文件的 HO-…），它們引用主鏈上的編號，例如提案的問題段要附 FB 編號。
- 回饋編號：batch1 是 FB-01～FB-30，練習 A 的 batch2 是 FB-31～FB-60，Final 的 final_batch 是 FB-101～FB-130。

鏈的中段長這樣，`trace.py chain` 一次檢查 PRB／INS／OPT → REQ → AC → MET／EVT，再加上 PRD 裡引用 prompt 的句子是否逐字存在：

```bash
uv run python scripts/trace.py chain
```

```
chain artifacts（prompt：prompts/booking_v1.md）
  需求表 7 列；Must（csv）7 條；驗收情境 23 列；對應表引用 15 段
  [OK  ] (a) prd.md 第 23 行 REQ-01：PRB-01、INS-01、OPT-B
  [OK  ] (a) prd.md 第 24 行 REQ-02：PRB-01、INS-02、OPT-B
  [OK  ] (a) prd.md 第 25 行 REQ-03：PRB-01、INS-03、INS-04、OPT-B
（略：(a) 其餘 4 條 REQ）
  [OK  ] (b) prioritization.csv → prd.md：Must 7 條都在 PRD 需求表
（略：(c) AC-01～AC-23 各對到哪條 REQ）
  [OK  ] (c) prd.md → acceptance.md：PRD 的 7 條 REQ 都有 AC
  [OK  ] (d) prd.md 的 MET：引用 12 個，都有定義
  [OK  ] (d) prd.md 的 EVT：引用 7 個，都有定義
  [OK  ] (d) acceptance.md 的 MET：引用 9 個，都有定義
  [OK  ] (d) acceptance.md 的 EVT：引用 8 個，都有定義
（略：(e) PRD 引用 prompt 的 15 段逐字核對）
總計：OK 51、FAIL 0
```

綠燈的意思是「接上了」，不是「接得對」。REQ-03 的那一列可以完美地指向 INS-03，而 INS-03 本身的推論是錯的；那要靠人讀（Ch 5 的「結論 × 回饋」核對表、Ch 20 的冷讀）。腳本把人從找漏接的苦工裡放出來，讓人把注意力放在意思上。

## 四、貫穿案例、兩條線與全課的結論

**案例**（Ch 2 會完整介紹）：預約系統賣給中型公司；示範租戶是北辰設計（虛構），台北辦公室；三間會議室以城市命名（Taipei 6 人、Tokyo 12 人、Seoul 4 人），這本身就是歧義來源。要評估的 AI 功能是「一句話訂會議室」，代號 **NLB**：使用者打一句中文，系統回提案（`propose`）、追問一題（`clarify`）或婉拒（`decline`）三者之一。回饋、請求、行事曆與產品事件**全部是合成的**，人物與公司都是虛構的。

**兩條線**：章節用 NLB 示範；練習 A～E 與 Final Project 一律換成第二個功能「AI 排會建議」，代號 **SCH**，讓你在沒看過答案的案例上套方法，而不是對著章節抄。SCH 有一個轉折要先知道：練習 B 用事前凍結的評分標準比三個方案，贏的是**不用模型**的規則式共同空檔查詢（OPT-B）。所以從練習 C 起，SCH 的 AI 只剩疊在 OPT-B 上面的一層：模型把一句話轉成查詢條件，再在後端算好的候選時段裡挑選與說明；空檔怎麼算，是後端的確定性計算。評估說非 AI 方案贏，AI 的範圍就縮到證據支持的那一段。

兩條線各自的請求集：

```bash
for f in data/requests/*.jsonl; do printf '%-36s %4s 筆\n' "${f#data/requests/}" "$(wc -l < "$f" | tr -d ' ')"; done
```

```
analysis_100.jsonl                    100 筆
calib_pool.jsonl                      155 筆
cost_20.jsonl                          20 筆
cost_hard_20.jsonl                     20 筆
poc_10.jsonl                           10 筆
sched_analysis_40.jsonl                40 筆
sched_final_additions.jsonl             4 筆
sched_poc_10.jsonl                     10 筆
sched_testset_20.jsonl                 20 筆
testset_50.jsonl                       50 筆
```

`sched_` 開頭的是 SCH，其餘是 NLB。Ch 2 會一份一份說每個檔怎麼合成、哪一章用。

**全課的結論，先講**。這門課最後沒有一個功能「上線」：

```bash
for f in artifacts/launch-decision.md artifacts/practice-e/launch-decision.md artifacts/final/launch-decision-final.md; do
  printf '%-44s ' "$f"; grep -m1 '^## 結論' "$f"; done
```

```
artifacts/launch-decision.md                 ## 結論：只開試點
artifacts/practice-e/launch-decision.md      ## 結論：不上線（no-go）
artifacts/final/launch-decision-final.md     ## 結論：不上線（no-go），而且多了一個新的擋下理由
```

- **NLB 只開試點（Ch 33）**：上線門檻在看到評測結果之前寫好、凍結、記下雜湊，判定時照事前寫的門檻判。卡在哪一條、差多少、門檻本身有沒有寫好，是 Part 7 的內容；Ch 28 之前的章節都不會用到它，所以這裡不先講。
- **NLB 的提案不回本（Ch 26）**：12 個月 ROI 保守 −99.8%、樂觀 −91%；模型費用只占 12 個月成本的 0.003%～0.036%，幾乎全部是人力（[KEY_NUMBERS §H](./lab/KEY_NUMBERS.md)）。請求因此改成兩段：先花兩週查證「有多少續約押在這個功能上」，過門檻才申請建置人力。
- **SCH 的 AI 層，練習 E 與 Final 都判不上線**：理由各自寫在練習 E 與 Final 的判定檔裡，做到那裡時再讀。

這不是失敗的課程，而是這門課要教的東西：**怎麼得到一個站得住的判斷**，不是怎麼保證上線。一個 PM 交出「只開試點，卡在哪一條門檻、差多少、下一版要改什麼」，比交出一句「評測看起來不錯」有用得多；前者每個字都能被追問、被重算，後者不能。為什麼結論是試點，要讀到 Ch 32–33 才完整；現在記住結論就好。

## 五、人負責目標、取捨與驗收；AI 負責研究、草稿與產出

這句話全課反覆出現。落到每一段，是這樣分的（「檢查」欄是確認那一段有沒有做對的腳本或人工步驟）：

| Part | Claude 做的（研究、草稿、產出） | PM 做的（目標、取捨、驗收） | 檢查 |
|---|---|---|---|
| 1 回饋 → 一頁需求 | 逐則拆觀察、提主題草稿、起草一頁需求 | 合併或拆分主題、改則數、換代表原句；判斷一則回饋**是否支持**結論 | `deid.py --check`、`trace.py cite` |
| 2 可行性 | 對難例產出提案（功能呼叫）；成本與能力的素材 | 事前寫 PoC 門檻（Ch 8 照實攤開一個事後補寫的反例）、選模型、決定送什麼資料、判 go／有條件 go／no-go | `grade.py`、`cost.py` |
| 3 問題定義 | 洞察卡草稿、發想三方案並逐格打分 | 凍結評分標準；Ch 13 裡 Claude 依標準選 OPT-A，PM 依標準文字改一格分數，結論翻成 OPT-B，並公開反方論點 | `trace.py cite`、`rice.py` |
| 4 PRD | PRD 草稿；扮沒有上下文的 RD 冷讀 | 審草稿；驗收情境由 PM 寫；冷讀找到的缺口分成改 PRD、待決、明確不做 | `trace.py chain`、`metrics` |
| 5 Skill | 照 skill 執行 | 切站、定閘門、決定新版 skill 採不採用 | 觸發測試、run log |
| 6 原型與提案 | 原型草稿、扮財務主管挑最站不住的數字 | 決定原型要回答什麼、提案的請求怎麼改、試點門檻 | Playwright、`proposal_numbers.py` |
| 7 評測 | AI 評審判大量輸出 | 逐筆讀輸出、寫判準、標註、校準評審、事前寫門檻並照判 | `grade.py`、`calibrate.py`、`compare.py`、`gate_check.py` |
| 8 案例 | 逐條審查宣稱有沒有證據支持 | 寫宣稱、選證據、決定公開哪些不好看的結果 | `trace.py evidence` |

規則只有一條：**凡是有 Claude 草稿的產物，都有一份紀錄寫人改了什麼、為什麼**：獨立的 `*-review.md`，或寫在產物檔尾的審查紀錄。獨立的那些：

```bash
ls artifacts/*review*.md artifacts/*/review.md
```

```
artifacts/deid-review.md
artifacts/final/review.md
artifacts/insights-review.md
artifacts/one-pager-review.md
artifacts/options-review.md
artifacts/practice-a/review.md
artifacts/practice-b/review.md
artifacts/practice-c/review.md
artifacts/prd-review.md
artifacts/prioritization-review.md
artifacts/skill-review-checklist.md
artifacts/themes-review.md
artifacts/validation-plan-review.md
```

其中 `deid-review.md` 記的是去識別的逐則替換（腳本產生，不是 Claude 草稿），`skill-review-checklist.md` 是 Ch 21–22 審 skill 輸出用的清單；其餘都是「Claude 草稿 → 人定案」的差異紀錄。能力地圖、PoC 報告、成本模型、提案等產物的審查紀錄寫在各自檔尾。

這些紀錄裡的「PM」要誠實交代：**參考產物的作者是寫這門課的 Claude（`claude-opus-5-5`），扮演 PM 審查 Claude 的草稿並定案，不是真人 PM**；Part 7 與練習 E 的標註也是作者依 gold 與判準逐筆寫理由標的。這不影響方法，但影響你怎麼讀「PM 改了什麼」：那是一個示範，不是業界的平均做法。

## 六、盤點時順手修掉的既有錯誤

讀既有章節時，有些事實是錯的。使用者同意（2026-12-02）一併修正，完整紀錄在 [lab/artifacts/fix-log.md](./lab/artifacts/fix-log.md)：

```bash
grep '^結果' artifacts/fix-log.md
```

```
結果：59 個檔案、修改 94 處（含 16 則 2026-12 註記），沒有 commit。
```

政策有五條，最重要的兩條是：**只修「錯的」，不修「舊的」**（不存在的模型 ID、錯的價格、算錯的數字要修；仍有效的舊模型 ID、標明時間基準的陳述不修）；**查不到第一手來源就不改**（官方文件、標準原文、原始碼，或實跑 tiktoken、sigma-cli、scipy、curl）。每一輪都是修正者查證並修改 → 另一個 agent 自己再查一次來源 → 主 session 讀完整個 `git diff`。

94 處分成兩種：改了原文的修正，與原文保留、旁邊加一行「> **2026-12 註**：……（依據：…）」的 16 則註記。程式碼裡的模型 ID 一律不換（換了可能讓原本能跑的程式回 400），改用註記。fix-log 依課程分節列出：AI 應用、harness、pstack、SDD、AI 資安、藍隊，以及其他課程（OWASP、產業分析、perf_bench、local_llm、n8n、Firebase、分潤）。和這門課最相關的幾條：

| 檔案 | 原本 | 改成 | 依據 |
|---|---|---|---|
| [AI 應用 Ch 25](../ai_applications/25-ops.md) | 用 `claude-sonnet-4-6-20250319` 示範釘版本 | 改用有效的 alias／snapshot 配對，補「4.6 世代起的 ID 不帶日期，本身就是固定 snapshot」 | 官方 Models overview；那個 ID 不存在 |
| [AI 應用 Ch 1](../ai_applications/01-llm-essentials.md) | Sonnet 4.6「超過 200k 的部分價格翻倍」 | 4.6 以後整個 1M 都是標準單價 | 官方 context windows 頁 |
| [AI 應用 Ch 2](../ai_applications/02-claude-ecosystem-map.md) | claude.ai 沒 MCP；Skills 不是 API 層的機制 | claude.ai 可用 custom connector 接遠端 MCP；Skills 在 claude.ai 與 API 也能用 | support.claude.com、Skills 文件 |
| [AI 應用 Ch 3](../ai_applications/03-claude-app.md) | Project knowledge「約 10MB」「不是 RAG」 | 以 context window 計；付費方案快滿時自動切 RAG | support.claude.com |
| [harness Ch 35](../harness_engineering/35-observability.md) | `claude-opus-4-8` 價目 (15.0, 18.75, 1.5, 75.0) | (5.0, 6.25, 0.5, 25.0) | 官方 pricing 頁 |
| [harness Ch 34](../harness_engineering/34-eval.md) | 「v4 81% (40/50)」 | 「80% (40/50)」 | 算術 |
| [SDD Ch 0](../spec_driven_development/00-environment-setup.md) | Claude Code 需要 Anthropic API 金鑰 | 需要訂閱或 Console 帳號，API 金鑰是另一種選項 | Claude Code setup 文件 |
| [SDD Ch 41](../spec_driven_development/41-sdd-security.md) | LLM06 Sensitive Information Disclosure | LLM02（2025 版編號） | OWASP LLM Top 10 |
| [AI 資安 Ch 23](../../security/ai_security/23-nist-ai-rmf.md) | EO 14110 讓 AI RMF「接近強制」（現在式） | 補上 EO 14110 已在 2025-01-20 撤銷 | Federal Register |
| [perf_bench Ch 4](../../systems/perf_bench/04-statistical-basics.md) | 把 hyperfine 的 `±` 當 95% 信賴區間 | `±` 是比值的標準差，不是信賴區間 | hyperfine 原始碼 |
| AI 應用 Ch 1、7、23 | （原文保留，加註） | 加註：取樣參數在新模型拒收非預設值，API 版本 2026-10-21 起一律 400 | fix-log 第二節 S03、X07 |
| [AI 應用 Ch 8](../ai_applications/08-tool-use.md)、Ch 20、練習 A | （原文保留，加註） | 加註：強制 `tool_choice` 在 Opus 5.5、Sonnet 5.5 回 400，改用 `auto`＋`strict` 或 structured outputs | fix-log 第二節 X06、S05 |

最後兩列正是本課的寫法來源：全課不教調 temperature（要談非確定性就同一輸入重跑多次比較），要 JSON 就用 structured outputs。

**盤點自己也會錯**。fix-log 第三節列出「查證後沒有修改」的項目，例如盤點標記 [AI 應用 Ch 15](../ai_applications/15-skills.md) 在 SKILL.md 裡用 `@檔名` 引用檔案是錯的，查官方文件後發現 skill 明列支援 `@path` 匯入，前提不成立，不改。標記不等於錯誤；查不到第一手來源，寧可不動。

## 七、本課和既有課程怎麼分工，以及怎麼讀

| 既有課程 | 它教什麼 | 本課怎麼用它 |
|---|---|---|
| [AI 應用](../ai_applications/README.md) | Claude 的產品線、prompt、API、tool use、MCP、Skills、eval 入門 | 先修；Part 0 與 Part 2 的底層 |
| [SDD](../spec_driven_development/README.md) | 需求工程、Given/When/Then、規格範本 | Part 1、Part 4 的機制；本課補 AI 功能的寫法 |
| [ai_bdd](../ai_bdd/README.md) | 會議室預約案例、example mapping、skill 工程 | 案例沿用；Part 4–5 的機制 |
| [pstack](../pstack/README.md) | skill 寫作、驗證、eval playbook、自我改進 | Part 5、Part 7 的機制 |
| [harness 工程](../harness_engineering/README.md) | agent 底層、eval、可觀測性、導入評估 | Part 2、Part 6–7 的機制 |
| [AI 資安](../../security/ai_security/README.md) | 資料遮罩、AI 安全政策 | Part 0 的 Ch 3、Part 2 的 Ch 10 |

**四種讀法**：

1. **從頭讀**：Ch 0 → Ch 39 照順序，每個 Part 後面做練習，最後 Final。練習換成 SCH，所以不會只是重抄章節。
2. **讀過 harness 或 pstack 的 eval 章**：Part 7 的「強」單元（附錄 8-2～8-4、9-2～9-4）先讀橋接段指到的舊章，本課的章節只讀缺口。
3. **時間有限、想先看最核心的一條線**：Ch 0、2、3、4、5、16、17、28、29、31、32、33、34。這條線從回饋到上線判定，跳過的章節在用到時會被連回去。
4. **選修**：選修 A（Ch 36–37）用的是 Ch 23 的原型與 Ch 24 的設計回饋，但也從 Ch 25 的交付文件與 Ch 33 的上線決策接著講，放在 Ch 33 之後讀；選修 B 的 Ch 38 在 Ch 18 之後隨時可讀，Ch 39 接著 Ch 27 的試點計畫與 Ch 33 的觀測計畫，同樣放在 Ch 33 之後。

**怎麼用 lab**：Ch 0 會帶你建環境（`cd ai/ai_pm/lab && uv sync`）。`lab/` 裡有全部的合成資料、腳本、凍結的模型輸出（`runs/`，每一次 run 的目錄都有 `MANIFEST.json` 記日期、模型、CLI 版本與輸入的 sha）與作者的參考產物（`artifacts/`）。章節裡的數字只來自 [KEY_NUMBERS.md](./lab/KEY_NUMBERS.md) 或凍結檔，而 KEY_NUMBERS 本身是腳本從凍結檔算出來的，可以自己核對：

```bash
uv run python scripts/key_numbers.py --check
```

```
KEY_NUMBERS.md 與凍結檔一致
```

**凍結輸出原則**：模型輸出每次都不同，所以章節引用的是作者 2026-12 那一次的凍結結果。你自己重跑會得到不同的草稿與略有不同的數字，這是正常的；比的是方法與判斷，不是逐字相同。要重跑就用新的 `--out`（例如 `runs/my_*`），不要覆寫凍結的目錄。claude.ai 介面的說法只引用查證過的事實表 `lab/facts/claude-ai-facts.md`，沒查證的標「未實測」。

## 底層機制：盤點怎麼做才不自欺

一張「repo 已經教過什麼」的表，最容易犯的錯是**樂觀**：讀到一個相關的標題，就判「有教」。盤點的四道關各擋一種樂觀：

| 關 | 擋什麼 | 本課哪裡用同一招 |
|---|---|---|
| 判定附逐字引文 | 憑印象說「Ch X 有講」 | Ch 4–5：主題表每條附原句 |
| 引文 grep 回原檔 | 引文是編的或改寫過 | Ch 5：`trace.py cite` 查逐字 |
| 對抗式審查、拿不準就降級 | 把「部分」說成「完整」 | Ch 20 冷讀、Ch 26 財務主管挑戰、Ch 34 逐條審查宣稱 |
| 連結核實檔案與標題 | 指向不存在的段落 | Ch 34：`trace.py evidence` 查錨點 |

這四道關沒有一道判斷「教得好不好」。引文逐字存在、連結指得到，只代表那一句話真的在那裡；那一句話夠不夠，仍是判斷。降級規則把判斷的方向固定成保守，代價是可能低估既有教材；我們選擇低估，因為高估的後果是讀者以為讀過了、其實沒有。

## 對比與取捨

| 做法 | 優點 | 缺點 |
|---|---|---|
| 從零寫一門 AI PM 課 | 不受舊教材牽制，口吻一致 | 重講 repo 已經教好的機制；和舊課的說法打架時沒人發現 |
| 只做一份索引，指回既有章節 | 最省 | PM 的缺口（回饋、問題定義、提案、試點、案例）沒人補；舊課的錯誤照樣留著 |
| **重排既有教材、橋接強單元、新寫弱與缺**（本課） | 缺口看得見；機制只講一次；順手修舊錯 | 依賴盤點的品質；舊章改版時橋接段要跟著核對 |

**為什麼不選「只做索引」？** 50 個單元裡有 24 個是弱或缺，索引指不到任何東西；而且盤點時找到的錯誤，有些就在索引會指過去的章節裡（例如 harness Ch 34 的百分比、AI 應用 Ch 3 的 Project 容量）。**為什麼不從零寫？** 26 個強單元的機制已經有人用實跑教過，重寫一次不會更好，只會多一個要維護的版本。

## 踩雷集錦

1. **把「強」當成可以跳過本課的章節。** 強只代表機制在既有章節教過；本課那章補的是 AI 功能與 PM 的那一段。跳過之前，先讀橋接段的那一兩句，確認缺口你已經會。
2. **把對照表當成外部課程的內容。** 50 個單元是我們從 13 句簡介拆出來的，連單元數都和它的 75 個不一樣。要知道那門課教什麼，去讀那門課。
3. **以為檢查腳本全綠就是做對了。** `trace.py chain` 的 51 個 OK 只證明編號接上了。接得對不對，要人讀；本課每一份 Claude 草稿旁邊的審查紀錄，就是人讀過的證據。
4. **把作者的參考產物當成標準答案。** 參考產物是寫這門課的 Claude 扮演 PM 定案的，有它的盲點（各章的審查紀錄有寫）。你的主題表和它不一樣，先檢查出處，再判斷誰對。
5. **看到「不上線」就以為方法失敗。** 結論是方法的輸出，不是方法的成績。一個照事前門檻判出「只開試點」的流程，比一個事後挑數字判出「上線」的流程可靠。

## 進階：自己替團隊的培訓課綱做一次盤點

照第二節的五步做。固定紀錄格式、平行 agent、寫進報告的三條限制，[ai_bdd Ch 1](../ai_bdd/01-course-map.md) 的「進階：這份對照表是怎麼做出來的」已經示範過，照它做；本課多出來、值得照抄的是三件事：

- **紀錄裡多一欄逐字引文**（檔案、標題、行號、原句）。沒有這一欄，第三步的 grep 驗證無從做起。
- **審查者的指示要給方向**：「拿不準就降級」比「請確認是否正確」有用，前者給了衝突時的預設答案。
- **分兩層判定**：先判有沒有（完整／部分／沒有），再在「部分」裡判深淺（強／弱）。一次判四級，reader 之間的界線會漂。

## 動手練習

1. **用對照表找路。** 在附錄找出你最熟的那門既有課程，挑一個它出現的「強」單元，打開本課對應章節的橋接段，用三行寫下「舊章給了什麼、本課補什麼、你已經會哪一半」。
2. **擴充檢查腳本。** 改 `$W/check_map.py`，多印一張「外部章 × 強／弱／缺」的分布（提示：單元編號 `-` 前面那一段就是外部章）。哪一章的「弱」最多？和本章第五節的分工表對照，那幾章是 PM 本業還是 AI 機制？
3. **讀一條沒有修改的紀錄。** 在 [fix-log.md](./lab/artifacts/fix-log.md) 第三節挑兩項，說明各自依政策第幾條不改。
4. **沿著編號鏈走一次。** 在 `artifacts/prd.md` 的需求表挑一條 REQ，用 `grep` 往前找到它引用的 INS 與那張洞察卡的 FB 編號，往後找到驗它的 AC。走完之後，對照 `trace.py chain` 對這條 REQ 印出的那幾行。

<details>
<summary>提示</summary>

- 第 2 題：`collections.Counter((l.split("|")[1].strip().split("-")[0], l.split("|")[4].strip()) for l in rows)`，再依外部章排序印出。
- 第 3 題：政策 1 是「只修錯的、不修舊的」，政策 3 是「查不到第一手來源就不改」。
- 第 4 題：`grep -n 'REQ-03' artifacts/prd.md artifacts/acceptance.md`；INS 的 FB 編號在 `artifacts/insights.md`。

</details>

## 本章重點整理

1. 本課對標一門外部課程的章節順序，但只讀得到它的課程頁；50 個單元是我們自己拆的，內容全部原創。
2. 盤點：8 個 reader、259 條判定、696 條引文逐字核實、對抗式審查把 3 條「完整」全部降級；結果強 26、弱 23、缺 1，完整 0。
3. 「完整」的標準是讀完既有章節就能替 AI 功能交出這個 PM 產物；repo 的例子多是確定性系統、讀者是工程師，所以總有一段要補。
4. 十段產物用一條編號鏈串起來（FB → INS → PRB → OPT → REQ → AC → MET ↔ EVT → FM → CR → TC → GATE → C ↔ EV），每一環有腳本檢查「接上了沒」，「接得對不對」要人讀。
5. 全課結論：NLB 只開試點，提案不回本；SCH 的 AI 層在練習 E 與 Final 都不上線。這門課教的是站得住的判斷，不是保證上線。
6. 人負責目標、取捨與驗收；AI 負責研究、草稿與產出。每一份 Claude 草稿旁邊都有人改了什麼的紀錄，參考產物的「PM」是寫這門課的 Claude。
7. 盤點時修了 59 個檔、94 處（含 16 則 2026-12 註記），政策是只修錯的、查不到第一手來源就不改。

## 自我檢核

- [ ] 不看本章，向同事解釋：為什麼對照表上的「強」不代表涵蓋了外部課程實際教的內容？（提示：它有幾章、幾個單元，我們讀得到什麼，50 個單元從哪裡來）
- [ ] 「強」和「弱」在本課的處理方式差在哪裡？為什麼 50 個單元裡沒有一個「完整」？
- [ ] 盤點的四道關各擋哪一種樂觀？
- [ ] 不看本章，寫出編號鏈從 FB 到 EV 的順序，標出哪兩處是雙向的。
- [ ] `trace.py chain` 全綠，能不能說 PRD 寫對了？為什麼？
- [ ] NLB 與 SCH 的 AI 層，上線判定各是什麼？NLB 的判定理由要讀到哪一章才完整？
- [ ] fix-log 的「只修錯的，不修舊的」，各舉一個該修與不該修的例子。
- [ ] 回想你最近交出的一份文件：哪些段落是你定的目標與取捨，哪些可以交給 AI 起草？

## 延伸閱讀

- **[INSPIRED: How to Create Tech Products Customers Love（2nd Edition）](https://www.wiley.com/en-us/INSPIRED%3A+How+to+Create+Tech+Products+Customers+Love%2C+2nd+Edition-p-9781119387503)** — Marty Cagan，Wiley（2017）
  - **讀哪裡**：第 10 章 The Product Manager；再翻第 50、51、55、56 章（Testing Usability／Testing Value／Testing Feasibility／Testing Business Viability）
  - **學到什麼**：PM 對什麼負責，對照本章第五節的分工；四種測試對應本課 Ch 11（可行性 × 價值）與 Ch 15（驗證計畫）要回答的問題
  - **前提知識**：無
- **[Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)** — Hamel Husain，個人部落格（2024）
  - **讀哪裡**：「The Types Of Evaluation」的三層（Level 1: Unit Tests、Level 2: Human & Model Eval、Level 3: A/B Testing）與「Looking At Your Traces」
  - **學到什麼**：三層評測正好對應本課的確定性檢查（`grade.py`）、AI 評審（Ch 31）與試點（Ch 27）；為什麼 Part 7 從讀輸出開始
  - **前提知識**：知道 prompt 與模型呼叫是什麼
- **[A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/)** — Hamel Husain，個人部落格（2025）
  - **讀哪裡**：「4. Bootstrapping Your AI With Synthetic Data Is Effective」、「6. Your AI Roadmap Should Count Experiments, Not Features」
  - **學到什麼**：第 4 節是本課用合成資料的依據；第 6 節主張路線圖數的是實驗而不是功能，可以對照本章「站得住的判斷，不是保證上線」這個結論
  - **前提知識**：讀過上一條更好
- **[AI Engineering: Building Applications with Foundation Models](https://github.com/chiphuyen/aie-book)** — Chip Huyen，O'Reilly（2025）
  - **讀哪裡**：第 1 章的 Planning AI Applications（Use Case Evaluation，第 28–29 頁）、第 4 章的 Design Your Evaluation Pipeline（第 200 頁起）
  - **學到什麼**：一本書串起「值不值得做」到「怎麼評」，可以當本課 Part 2 與 Part 7 之間的總覽；資源庫說明本書有繁體中文版
  - **前提知識**：知道 LLM 的基本用法

## 附錄：50 單元對照表

怎麼讀這張表：

- **單元**是我們從外部課程 13 章的簡介拆出來的（P＝先修、1～10＝01～10 章、A＝選修 A UI/UX、B＝選修 B 數據與 SQL）。
- **repo 既有教材**列盤點時挑出的最相關章節（最多三個，順序即相關程度）；本課對應章的橋接段會指到其中的具體段落。
- **覆蓋**：強＝機制已教過，本課橋接、只寫缺口；弱＝只碰到一部分，本課新寫；缺＝repo 沒有。沒有「完整」，理由見第二節。
- 練習與 Final 不在表裡：練習 A 對應 01（Part 1）、B 對應 02–03（Part 2–3）、C 對應 04–05（Part 4–5）、D 對應 06–07（Part 6）、E 對應 08–09（Part 7），Final 對應全課。盤點的原始紀錄（每條判定與引文）沒有放進 repo，這張表是它的結果；數字摘要在 [lab/facts/course-audit.md](./lab/facts/course-audit.md)。

| 單元 | 主題 | repo 既有教材 | 覆蓋 | 本課 |
|---|---|---|---|---|
| P-1 | Claude 帳號與工作環境 | [AI 應用 Ch 3](../ai_applications/03-claude-app.md)、[AI 應用 Ch 2](../ai_applications/02-claude-ecosystem-map.md) | 弱 | [Ch 0](./00-environment-setup.md) |
| P-2 | 工作資料夾與練習素材 | [AI 應用 Ch 3](../ai_applications/03-claude-app.md) | 弱 | [Ch 2](./02-case-and-data.md) |
| P-3 | 資料安全與去識別化 | [AI 資安 Ch 21](../../security/ai_security/21-data-masking.md)、[AI 資安 Ch 26](../../security/ai_security/26-ai-security-policy.md)、[harness Ch 35](../harness_engineering/35-observability.md) | 強 | [Ch 3](./03-deidentify-before-ai.md) |
| 1-1 | 用 AI 整理使用者回饋 | [ai_bdd Ch 9](../ai_bdd/09-rule-files.md)、[AI 應用 練習 A](../ai_applications/practice-a-prompting.md) | 弱 | [Ch 4](./04-feedback-synthesis.md) |
| 1-2 | 專案起點卡 | [AI 應用 Final](../ai_applications/final-project-ship-it.md)、[pstack Ch 6](../pstack/06-prompting-poteto-mode.md)、[SDD Ch 30](../spec_driven_development/30-kiro.md) | 強 | [Ch 6](./06-starter-card-one-pager.md) |
| 1-3 | 一頁需求文件 | [SDD Final](../spec_driven_development/final-project-ship-with-sdd.md)、[ai_bdd Ch 12](../ai_bdd/12-spec-kit-1x.md) | 強 | [Ch 6](./06-starter-card-one-pager.md) |
| 1-4 | 回原始資料核對 AI 分析 | [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md)、[SDD Ch 44](../spec_driven_development/44-trust-ladder.md)、[ai_bdd Ch 12](../ai_bdd/12-spec-kit-1x.md) | 強 | [Ch 5](./05-grounding-check.md) |
| 2-1 | AI 能做與不能做 | [harness Ch 41](../harness_engineering/41-when-to-agentify.md)、[ai_bdd Ch 2](../ai_bdd/02-vibe-coding-vs-engineering.md)、[AI 應用 Ch 0](../ai_applications/00-mental-models.md) | 強 | [Ch 7](./07-ai-capability-boundaries.md) |
| 2-2 | 可行性與價值評估 | [harness Ch 41](../harness_engineering/41-when-to-agentify.md)、[ai_bdd Ch 15](../ai_bdd/15-research-and-analysis-skills.md) | 弱 | [Ch 11](./11-feasibility-value.md) |
| 2-3 | 每次成功任務成本 | [harness Ch 34](../harness_engineering/34-eval.md)、[harness Ch 37](../harness_engineering/37-cost-latency-optimization.md)、[AI 應用 Final](../ai_applications/final-project-ship-it.md) | 強 | [Ch 9](./09-cost-per-successful-task.md) |
| 2-4 | 資料分級與安全 | [AI 資安 Ch 26](../../security/ai_security/26-ai-security-policy.md)、[AI 應用 Ch 21](../ai_applications/21-observability.md) | 強 | [Ch 10](./10-data-classification.md) |
| 3-1 | 有出處的洞察 | [AI 應用 Ch 19](../ai_applications/19-rag.md)、[pstack Ch 7](../pstack/07-investigation-how-why.md)、[ai_bdd Ch 9](../ai_bdd/09-rule-files.md) | 強 | [Ch 12](./12-insights-problem-statement.md) |
| 3-2 | 問題定義 | [SDD Final](../spec_driven_development/final-project-ship-with-sdd.md)、[ai_bdd Ch 8](../ai_bdd/08-translation-sandwich.md) | 弱 | [Ch 12](./12-insights-problem-statement.md) |
| 3-3 | 比較三個解法 | [pstack Ch 18](../pstack/18-architect-arena.md)、[ai_bdd Ch 15](../ai_bdd/15-research-and-analysis-skills.md)、[harness Ch 41](../harness_engineering/41-when-to-agentify.md) | 強 | [Ch 13](./13-three-solutions.md) |
| 3-4 | 需求優先排序 | [ai_bdd Ch 18](../ai_bdd/18-clarify-skill.md)、[ai_bdd Ch 16](../ai_bdd/16-tasks-binder.md) | 弱 | [Ch 14](./14-prioritization.md) |
| 3-5 | 最小驗證計畫 | [pstack Ch 9](../pstack/09-feature-refactoring.md)、[pstack Ch 14](../pstack/14-verification-principles.md)、[SDD Ch 42](../spec_driven_development/42-when-not-to-use-sdd.md) | 弱 | [Ch 15](./15-validation-plan.md) |
| 4-1 | AI 功能 PRD | [SDD Final](../spec_driven_development/final-project-ship-with-sdd.md)、[AI 應用 Ch 20](../ai_applications/20-eval.md)、[ai_bdd Ch 13](../ai_bdd/13-plan-anatomy-review.md) | 強 | [Ch 16](./16-ai-prd.md) |
| 4-2 | 驗收情境 | [SDD Ch 10](../spec_driven_development/10-acceptance-criteria-bdd.md)、[ai_bdd Ch 29](../ai_bdd/29-example-mapping.md)、[AI 應用 Ch 20](../ai_applications/20-eval.md) | 強 | [Ch 17](./17-acceptance-scenarios.md) |
| 4-3 | 指標字典 | [SDD Ch 12](../spec_driven_development/12-use-cases-nfr.md)、[harness Ch 34](../harness_engineering/34-eval.md) | 弱 | [Ch 18](./18-metrics-dictionary.md) |
| 4-4 | 事件規格 | [AI 應用 Ch 21](../ai_applications/21-observability.md)、[harness Ch 35](../harness_engineering/35-observability.md) | 弱 | [Ch 19](./19-event-spec.md) |
| 4-5 | 冷讀找缺口 | [ai_bdd Ch 29](../ai_bdd/29-example-mapping.md)、[ai_bdd Ch 18](../ai_bdd/18-clarify-skill.md)、[pstack Ch 6](../pstack/06-prompting-poteto-mode.md) | 強 | [Ch 20](./20-cold-read.md) |
| 5-1 | 分階段工作流 | [ai_bdd Ch 15](../ai_bdd/15-research-and-analysis-skills.md)、[pstack Final](../pstack/final-project-course-mode.md)、[SDD Ch 38](../spec_driven_development/38-build-your-own-pipeline.md) | 強 | [Ch 21](./21-workflow-to-skills.md) |
| 5-2 | 方法存成 Skill | [pstack Ch 28](../pstack/28-skill-authoring.md)、[ai_bdd Ch 5](../ai_bdd/05-skill-creator.md)、[AI 應用 Ch 15](../ai_applications/15-skills.md) | 強 | [Ch 21](./21-workflow-to-skills.md) |
| 5-3 | 執行紀錄 | [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md)、[SDD 練習 E](../spec_driven_development/practice-e-spec-kit-run.md)、[ai_bdd Ch 6](../ai_bdd/06-workflows-are-grown.md) | 強 | [Ch 22](./22-run-log-versioning.md) |
| 5-4 | Skill 版本管理 | [pstack Ch 28](../pstack/28-skill-authoring.md)、[ai_bdd Ch 17](../ai_bdd/17-constitution-and-presets.md)、[ai_bdd Ch 11](../ai_bdd/11-skill-engineering-skill.md) | 強 | [Ch 22](./22-run-log-versioning.md) |
| 6-1 | 可點擊原型 | [pstack Ch 9](../pstack/09-feature-refactoring.md)、[AI 應用 Ch 3](../ai_applications/03-claude-app.md) | 弱 | [Ch 23](./23-clickable-prototype.md) |
| 6-2 | 文字型 PoC | [AI 應用 Ch 4](../ai_applications/04-prompting.md)、[AI 應用 練習 A](../ai_applications/practice-a-prompting.md)、[AI 應用 Final](../ai_applications/final-project-ship-it.md) | 強 | [Ch 8](./08-text-poc.md) |
| 6-3 | 原型分享與權限 | [cloud_container_security Ch 9](../../security/cloud_container_security/09-s3-storage-security.md) | 弱 | [Ch 24](./24-share-and-design-feedback.md) |
| 7-1 | 工程交付文件 | [SDD 練習 D](../spec_driven_development/practice-d-write-a-spec.md)、[SDD Ch 43](../spec_driven_development/43-sdd-in-teams.md)、[ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) | 強 | [Ch 25](./25-engineering-handoff.md) |
| 7-2 | 設計回饋 | [ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md)、[pstack 練習 B](../pstack/practice-b-principle-review.md) | 弱 | [Ch 24](./24-share-and-design-feedback.md) |
| 7-3 | 一頁商業提案 | [harness Ch 41](../harness_engineering/41-when-to-agentify.md)、[pstack Ch 31](../pstack/31-critique-tradeoffs.md)、[pentest Ch 3](../../security/pentest/03-report-as-deliverable.md) | 弱 | [Ch 26](./26-business-proposal.md) |
| 7-4 | 試點計畫 | [harness Ch 42](../harness_engineering/42-gradual-rollout-trust.md)、[harness 練習 F](../harness_engineering/practice-f-adoption-assessment.md) | 強 | [Ch 27](./27-pilot-plan.md) |
| 8-1 | 讀 100 筆真實輸出 | [pstack Ch 29](../pstack/29-eval-playbook.md)、[harness Ch 38](../harness_engineering/38-failure-modes-debugging.md)、[AI 應用 Final](../ai_applications/final-project-ship-it.md) | 弱 | [Ch 28](./28-error-analysis.md) |
| 8-2 | 失敗分類表 | [ai_bdd Ch 6](../ai_bdd/06-workflows-are-grown.md)、[pstack Ch 30](../pstack/30-self-improvement-loop.md)、[harness Ch 38](../harness_engineering/38-failure-modes-debugging.md) | 強 | [Ch 29](./29-failure-taxonomy-criteria.md) |
| 8-3 | 通過／不通過標準 | [harness Ch 34](../harness_engineering/34-eval.md)、[ai_bdd Ch 5](../ai_bdd/05-skill-creator.md) | 強 | [Ch 29](./29-failure-taxonomy-criteria.md) |
| 8-4 | 50 題測試集 | [harness Ch 34](../harness_engineering/34-eval.md)、[AI 應用 練習 D](../ai_applications/practice-d-rag-eval.md)、[ai_bdd Ch 24](../ai_bdd/24-testplan-skill.md) | 強 | [Ch 30](./30-test-set.md) |
| 9-1 | 校準 AI 評審 | [harness Ch 34](../harness_engineering/34-eval.md)、[pstack Ch 29](../pstack/29-eval-playbook.md) | 弱 | [Ch 31](./31-judge-calibration.md) |
| 9-2 | 兩版逐題比較與重跑 | [harness 練習 E](../harness_engineering/practice-e-eval-tracing.md)、[harness Ch 34](../harness_engineering/34-eval.md)、[pstack Ch 29](../pstack/29-eval-playbook.md) | 強 | [Ch 32](./32-version-comparison.md) |
| 9-3 | 上線門檻表 | [harness Ch 42](../harness_engineering/42-gradual-rollout-trust.md)、[harness Ch 34](../harness_engineering/34-eval.md) | 強 | [Ch 33](./33-launch-gates-monitoring.md) |
| 9-4 | 上線後觀測 | [AI 應用 Ch 21](../ai_applications/21-observability.md)、[harness Ch 42](../harness_engineering/42-gradual-rollout-trust.md) | 強 | [Ch 33](./33-launch-gates-monitoring.md) |
| 10-1 | 一頁產品案例 | [AI 應用 Final](../ai_applications/final-project-ship-it.md)、[SDD Final](../spec_driven_development/final-project-ship-with-sdd.md) | 弱 | [Ch 34](./34-case-study-evidence.md) |
| 10-2 | 證據索引 | [pstack Ch 26](../pstack/26-figure-it-out-decision-log.md)、[SDD Final](../spec_driven_development/final-project-ship-with-sdd.md) | 強 | [Ch 34](./34-case-study-evidence.md) |
| 10-3 | 展示稿 | [chinese_debate Ch 8](../../debate/chinese_debate/08-opening-speech.md)、[mtk_firmware Ch 42](../../interview/mtk_firmware/42-behavioral-interview.md) | 弱 | [Ch 35](./35-demo-script-30-day-plan.md) |
| 10-4 | 30 天行動計畫 | [english_reading Final](../../languages/english_reading/final-project-reading-plan.md)、[pstack Ch 31](../pstack/31-critique-tradeoffs.md) | 弱 | [Ch 35](./35-demo-script-30-day-plan.md) |
| A-1 | 介面設計基本規則 | — | 缺 | [Ch 36](./36-ui-basics-four-states.md) |
| A-2 | 四種介面狀態 | [AI 應用 Ch 25](../ai_applications/25-ops.md)、[harness Ch 8](../harness_engineering/08-streaming.md) | 弱 | [Ch 36](./36-ui-basics-four-states.md) |
| A-3 | 無障礙檢查 | [ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md) | 弱 | [Ch 37](./37-accessibility-usability.md) |
| A-4 | 用試用回饋修原型 | [ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md)、[AI 應用 Final](../ai_applications/final-project-ship-it.md) | 弱 | [Ch 37](./37-accessibility-usability.md) |
| B-1 | 產品數據基礎 | [industry_analysis Ch 24](../../soft_skills/industry_analysis/24-industry-kpis.md)、[threads_shopee_affiliate workflow](../../passive_income_with_ai/threads_shopee_affiliate/workflow.md) | 弱 | [Ch 38](./38-product-data-basics.md) |
| B-2 | SQL 基礎 | [database_internals 練習 D](../../databases/database_internals/practice-d-sql-engine.md) | 弱 | [Ch 39](./39-sql-product-questions.md) |

盤點與地圖到這裡。下一章把鏡頭拉近到案例本身：預約系統、北辰設計、三間以城市命名的會議室，以及 lab 裡每一份合成資料是怎麼來的、該放在哪一層。

→ [Ch 2 — 貫穿案例與練習資料：一句話訂會議室](./02-case-and-data.md)
