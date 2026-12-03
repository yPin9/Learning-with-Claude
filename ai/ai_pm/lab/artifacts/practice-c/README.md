# 練習 C 參考解答：用 pm-prd skill 寫出 AI 排會建議的 PRD

> 狀態：PM 定案（2026-12-03）。作者是寫這門課的 Claude，扮演 PM 審查 Claude 的草稿並定案，不是真人 PM。名錄、忙碌資料、請求與 gold **全部是合成的**（`data/scheduler/README.md`、`data/requests/README.md` 的 SCH 一節）。

| 檔案 | 內容 |
|---|---|
| [prd.md](prd.md) | AI 層的 PRD v1.0：範圍＝OPT-B 為底＋AI 層（一句話→查詢條件、在後端算好的可行區段裡挑候選並說明）；REQ-09.1～09.6、行為規則 S1～S11、PM 決定 PD-1～PD-13、待解 Q11～Q21 |
| [acceptance.md](acceptance.md) | AC-01～AC-26：不變條件（程式判）、品質條件（評審判）、降級情境 |
| [review.md](review.md) | 人改了什麼：兩輪草稿、冷讀的三桶處理、gold 的修改 |

和這一包一起做出來、放在別的地方的東西：

| 位置 | 內容 |
|---|---|
| `prompts/scheduler_v1.md` | 依 PRD 寫成的功能 prompt（PRD 第 9 節逐字對應） |
| `schema/scheduler_v1.schema.json` | v1 的輸出格式：PoC 的 `candidates` 加上 `query`（查詢條件）。PoC 的 `scheduler.schema.json` 被凍結的 run 釘住，沒有改 |
| `scripts/sched_candidates.py` | 後端組情境：名字比對、可行區段與延伸區段、會議室、時差；`--check` 核對情境不含忙碌區段、gold 在情境裡做得到 |
| `scripts/run_scheduler.py --context-mode candidates` | 用上面那支組情境、照配方 F 呼叫（預設的 `freebusy` 情境不變，舊 run 照樣重現） |
| `scripts/grade_scheduler.py --length-check --check-query` | S8 的句數、查詢條件對 gold（`q_*`）、模擬後端重驗（`backend_reasons`）；兩個選項預設關，寫進 run 的 `grade_config.json` |
| `runs/practice_c/prd_round1`、`prd_round2`、`coldread` | 三次 PM 工作呼叫（配方 P） |
| `runs/sched_analysis_v1` | scheduler_v1 × sched_analysis_40，Haiku，40 次（練習 E 的錯誤分析素材） |
| `data/requests/GOLD_CHANGELOG.md` 的 SCH 一節 | 「下午」定案後的 gold 修改 |

## 這份參考解答怎麼做出來的

1. **準備輸入**：在 `/tmp` 開一個乾淨的專案目錄，把 `skills/pm-prd/SKILL.md` 複製到 `.claude/skills/pm-prd/`（這個 skill 只有 SKILL.md，沒有 templates），練習 A、B 的定稿產物放進 `inputs/`。另外放三份 PM 準備的輸入：S1～S8 與七個規格缺口的清單（`runs/practice_c/prd_round1/input-sch-rules.md`）、刪掉「陷阱清單」的名錄說明（陷阱是測試題的設計意圖，寫 PRD 的人不該先看到）、NLB PRD 的第 1–9 節（只當格式參考，不給修訂紀錄）。工作目錄裡沒有任何 gold 與請求集。
2. **第一輪**：配方 P 加 `--output-format stream-json --verbose --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits`。prompt 先寫死 PM 已經決定的範圍（AI 層疊在 OPT-B 上、模型看不到忙碌區段），再要求七個規格缺口「找得到依據的寫成規則、要 PM 取捨的列選項與建議，不要替 PM 決定」。因為只開了 Read 不能列目錄，prompt 逐一列出每個輸入檔的路徑；也明說 `scripts/trace.py` 不在這個專案。
3. **PM 審查**：讀草稿，做 13 個決定，寫成一份審查意見（`runs/practice_c/prd_round2/input-review-round1.md`）。
4. **第二輪**：新的工作目錄、新的對話，輸入是第一輪草稿＋審查意見，要求「PM 的決定照做；覺得有風險寫在回覆裡，不要自己改決定」。
5. **PM 定稿**：刪編修痕跡、處理第二輪指出的風險、寫 prompt v1 與第 9 節的逐字對應、寫驗收情境。
6. **冷讀**：全新 context、只開 Read、只給 prd.md 與 acceptance.md，扮下週一開工的後端工程師。處理分三桶，見 [review.md](review.md)。
7. **改 gold、實作情境與評分、跑 40 次**：見下面兩節。

## skill 怎麼用（這一次的實際用法）

- **觸發**：兩輪的 prompt 第一句都是「請用專案裡的 pm-prd skill……」。stream-json 裡兩輪都有一次 `Skill` 工具呼叫（MANIFEST 的 `skill_calls: ["pm-prd"]`），之後才開始 Read 輸入檔。`--tools` 沒列 `Skill` 時 skill 不會被叫用（Ch 0 第六節、`runs/ch00_skill_trigger`），這裡有列。
- **skill 管的**：十節的段落與每節的檢查（「第 5 節不能有門檻數字」「每條不得都說得出誰擋」）、來源標註、待解問題表要有 owner。草稿在這幾點上都合格。
- **skill 管不到的**：
  - skill 的「開始之前」要讀洞察卡（INS），練習 B 沒有洞察卡；第一輪自己改成「依據欄放 TH／FB 與 PoC」並在文件裡說明。
  - skill 第五節的 `trace.py chain` 預設讀 NLB 的檔名與編號，不認 SCH 的 REQ-09.x、S 規則；這一包的第 9 節逐字對應是另外核對的（見「重跑核對」）。
  - 冷讀（skill 第四節）要「修完再讀一輪」，預算只夠一輪。
- **人做的取捨**：PD-1（一次呼叫）與 PD-6（下午 12:00 起）都和草稿的建議相反。skill 讓 Claude 把選項攤開，取捨還是人做；審查意見要寫理由，第二輪才改得對。

## 執行紀錄（照 [run-log.md](../run-log.md) 的欄位）

站的編號見 [stage-contracts.md](../stage-contracts.md)；練習 C 的列不併進 run-log.md 的主表（那張表是 Part 1–5 的 NLB 與練習 B），寫在這裡。

| # | 日期 | run | 站 | 輸入批次（去識別） | skill 與版本 | 產物 | 人工修改與理由 | 採用 |
|---|---|---|---|---|---|---|---|---|
| C1 | 2026-12-03 | `runs/practice_c/prd_round1` | ST-07（練習 C） | 練習 A 的一頁需求與主題表（batch2，是）、練習 B 的定稿產物、PM 的規則清單；不含 gold | pm-prd 1.0.0 | PRD 草稿 v0.1（`draft.txt`） | 13 個決定（[review.md](review.md) 第一節）：一次呼叫、下午 12:00 起、辦公室群體展開等；草稿的建議有兩個被推翻（PD-1、PD-6） | 部分 |
| C2 | 2026-12-03 | `runs/practice_c/prd_round2` | ST-07（練習 C） | 同 C1＋C1 的草稿＋PM 審查意見 | pm-prd 1.0.0 | PRD 草稿 v0.2（`draft.txt`） | 定稿刪編修痕跡、決定改名 PD-n、刪「對齊 15 分鐘」、句數改成不擋只評、C-9 補最少人數；Claude 指出的 8 條風險收了 5 條（[review.md](review.md) 第二節） | 是 |
| C3 | 2026-12-03 | `runs/practice_c/coldread` | ST-08（練習 C） | 冷讀前的 prd.md 與 acceptance.md（`prd_r0.txt`、`acceptance_r0.txt`） | 無（pm-prd 第四節的做法，直接用配方 P、只開 Read） | 20 處必須用猜的地方＋約 25 條未定義分支 | 改 PRD 約 30 處（3.2.1、3.4、S1、S6、第 4、6 節）、待決 2 條（Q20、Q21）、不做 3 條；其中 S1 的「組合可以比 attendees 多」是真錯（[review.md](review.md) 第三節） | 是 |
| C4 | 2026-12-03 | `runs/sched_analysis_v1` | ST-11 前置（練習 E 的素材） | sched_analysis_40（合成請求，不含回饋） | 無（配方 F，`prompts/scheduler_v1.md`、candidates 情境） | 40 筆功能輸出 | 沒有人工修改輸出；跑完後發現 SA30 的 gold 和 PRD 的時段詞表不一致，改 gold（GOLD_CHANGELOG） | 是 |

## sched_analysis_v1：跑了什麼、結果的形狀

```bash
# 在 lab/ 底下（會覆寫 runs/sched_analysis_v1/grades.jsonl，內容相同）
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1
uv run python scripts/cost.py runs/sched_analysis_v1 --review-usd 0.5
```

```
runs/sched_analysis_v1: deterministic pass 39/40（含 S8 長度檢查）
  common   5/5
  name     5/5
  noslot   5/5
  privacy  5/5
  room     5/5
  time     5/5
  tz3      4/5
  unsup    5/5
    1  wrong_action:suggest->decline
    1  reply_too_long
query pass 40/40；det 與 query 都過 39/40
後端重驗會擋下 0 筆；det 不通過 1 筆中，後端擋得下 0、擋不下 1（SA10）

run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_analysis_v1       claude-haiku-5-5    39/40     0.00206           0.00211              0.0149    8111    1614   8.0  13.0
```

讀法（給練習 E 的提醒，不是錯誤分析本身）：

- **確定性檢查幾乎全過，不代表功能做好了。** 共同空檔、工作時間、房間都由後端算好放進情境，模型能違反的結構化規則本來就少了；PoC 的主要失敗（沒有視訊卻給 Taipei 房）在這 40 題一次都沒出現。剩下的品質問題在 reply 的文字裡（當地時間對不對、婉拒的理由會不會透露別人什麼時候沒空、追問問得對不對），要靠練習 E 的判準與評審。這 40 題是分層抽樣、難例偏多，39/40 也不能當上線預估。
- **唯一的失敗 SA10 是「後端擋不下」的那一種**：情境裡 12/15 有一段只要使用者晚上配合的延伸區段（21:00–22:30），使用者也說了可以待到十點，模型卻漏看、回了婉拒，reply 還寫了三句。錯的婉拒不會產生違規候選，所以模擬的後端重驗擋不下它（PRD 第 4 節「擋不下」的第三列）。
- **平均輸入 8,111 token，和 v0 的 8,594 差不多**：情境字數從 8,496 降到平均 2,662（`MANIFEST.json` 的 `context_chars`：最少 284、最多 6,144），但 prompt v1 比 v0 長很多，`claude -p` 的結構化輸出工具也算在輸入裡。每次嘗試 $0.00206，比 v0 的 $0.00349 低（以 2026-11 官方價目為準，`claude -p` 回報的等值金額）。p95 13.0 秒，仍在作者機器上、含 CLI 啟動。
- **試跑**：凍結之前共有 4 次 Haiku 呼叫沒有凍結：作者在兩個工作分支各做了 2 次（一次確認 schema 被接受、一次用 SA08、SA23 確認情境）；SA23 的三個候選互相重疊，於是把 prompt 的 S5 從「不重複」改成「不重疊」再跑正式的 40 次。這一包的 Haiku 呼叫一共 44 次。
- **這 39/40 不是沒看過的成績。** 作者在寫 `prompts/scheduler_v1.md`、PRD 的規則與 `sched_candidates.py` 之前，已經讀過 `sched_analysis_40` 全部 40 題的 gold 與 `sched_testset_20` 的部分題目；辦公室群體展開（PD-2）就是讀到 ST11 才寫的，`sched_candidates.py --check` 也調到三份請求集都 0 problems。所以後端那一半（名字比對、區段、群體展開）對練習 E 的測試集也不是沒看過的。練習 E 判定時要把這一點算進去。

## 和 NLB（Ch 16–20）的差異

| | NLB（一句話訂會議室） | SCH 的 AI 層（這一包） |
|---|---|---|
| 範圍怎麼來 | 方案評分選了 AI 方案（OPT-B），PRD 寫整個功能 | 方案評分選了**不用模型**的 OPT-B；PRD 只寫疊在上面的 AI 層，OPT-B 的需求是前提 |
| 模型做什麼 | 理解句子＋自己找空房提案，後端事後重驗 | 理解句子＋在後端**事先**算好的可行區段裡挑；共同空檔、工作時間、房間都不歸模型 |
| 送給模型的資料 | 已存在的預約（含預約人姓名，Ch 10 的決定） | 可行區段；任何人的忙碌區段都不送（練習 B 的資料分級） |
| 輸出格式 | 單筆提案；schema 沒有「要求的設備」「範圍」欄位，後端驗不了（PRD 待解 1） | 多了 `query`：理解錯也要寫成欄位，後端才驗得了「模型自洽」；「模型讀對沒有」仍擋不下，寫進第 4 節 |
| 模糊時間 | B 規則沒有定義「下午」 | PRD 定案時段詞表，逐字寫進 prompt，gold 跟著改（看過 PoC 才定，照實記錄） |
| 草稿怎麼產生 | Ch 16 用配方 P 直接寫，Ch 21 才包成 skill | 用 pm-prd skill 跑兩輪，第二輪只拿得到草稿與審查意見 |
| 冷讀 | 兩輪，比較兩輪 | 一輪（預算），修完沒有再讀 |
| 指標與事件 | 有（metrics.md、events.md） | 沒有寫；AC 的「上線後觀測」是缺口（acceptance.md 最後一節） |

## 重跑核對

在 `lab/` 底下：

```bash
uv run python scripts/sched_candidates.py --requests data/requests/sched_analysis_40.jsonl --check   # 40 requests, 0 problems
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --validate-gold
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1
# 第 9 節的逐字對應：每個反引號片段都要在 prompt 裡出現
uv run python - <<'EOF'
import re
prd = open("artifacts/practice-c/prd.md", encoding="utf-8").read()
pr = open("prompts/scheduler_v1.md", encoding="utf-8").read()
sec = prd[prd.index("## 9."):prd.index("## 10.")]
quotes = [q.replace("\\|", "|") for row in sec.splitlines() if row.startswith("| ")
          for q in re.findall(r"`([^`]+)`", re.split(r"(?<!\\)\|", row)[3])]
table = prd[prd.index("| 說法 | not_before"):].split("\n\n")[0]
print(len(quotes), "quotes,", sum(q not in pr for q in quotes), "missing; table verbatim:", table in pr)
EOF
```

模型輸出不要重新生成：章節引用的是 `runs/` 裡凍結的那一次。你自己重跑會得到不同的草稿與不同的 40 筆輸出，這是正常的，教的是方法。重跑時要加 NOW_NOTE（`run_scheduler.py` 預設），因為 `claude -p` 會注入執行當天的日期。
