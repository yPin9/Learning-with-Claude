# 練習 D 參考解答：AI 排會建議的 AI 層，從原型到提案

> 狀態：PM 定案（2026-12-03）。作者是寫這門課的 Claude，扮演 PM 審查 Claude 的草稿並定案，不是真人 PM。名錄、忙碌資料、請求、產品事件**全部是合成的**（`data/scheduler/README.md`、`data/README.md`）。
> 範圍：練習 B 的方案評分選了不用模型的 OPT-B（規則式共同空檔查詢），練習 C 的 PRD 只寫疊在它上面的 AI 層。這一包的四份產物都照這個範圍：**AI 層的價值、成本、風險一律和「只有 OPT-B」比，不和現況比。**

| 檔案 | 內容 |
|---|---|
| [prototype/](prototype/README.md)（README、index.html、fixtures.json、check_prototype.py、screenshots/） | 單一路徑原型：一句話 → 候選卡（每位與會者當地時間、房間或純線上、為什麼列這個時段）→ 選一個；追問、婉拒（放寬建議與改寫再試）、載入、錯誤、OPT-B 表單；變體 local／why／reply／fresh |
| [handoff.md](handoff.md) | 工程交付文件的差額版（SH-1.0）：詞彙、候選計算的契約（`feasible_slots`）、和 OPT-B 的介面、行事曆同步與新鮮度；阻擋項 SB-1 |
| [proposal.md](proposal.md)、[proposal_numbers.json](proposal_numbers.json) | 七欄提案：保守 ROI −98%、樂觀 +22.9%（只在「每月 10,080 場會」的假設下）；請求是 Stage 0 先量「表單是不是瓶頸」，不花 AI 層的建置人週（要一個 OPT-B 表單示意版）；決策規則用保守成本與 OPT-B 量到的會議數 |
| [pilot-plan.md](pilot-plan.md)、[pilot_sample_size.json](pilot_sample_size.json) | 試點：影子模式（模型的條件對主辦人自己填的表單）→ 小群體顯示，對照組只有 OPT-B；主要指標量不出合理的差，價值證據放在 Stage 0，試點負責安全與描述 |

和這一包一起做出來、放在別的地方的東西：

| 位置 | 內容 |
|---|---|
| `scripts/sched_prototype_fixtures.py` | 原型的假資料：從 `runs/sched_analysis_v1` 摘出 8 筆凍結輸出（只挑確定性與查詢條件檢查都通過的），加上後端算的卡片資料；`--check` |
| `scripts/sched_proposal_numbers.py` | 提案數字（照 Ch 26 `proposal_numbers.py` 的做法另存，沒有改 NLB 的腳本）；`--check` |
| `scripts/sched_pilot_sample_size.py` | 試點樣本數（重用 Ch 27 `pilot_sample_size.py` 的公式）；`--check` |
| `runs/practice_d/prototype` | 原型草稿：pm-prototype skill，配方 P，1 次 Opus |
| `runs/practice_d_playwright` | Playwright 檢查：定稿 16／16、草稿 13／16；15 張截圖的 sha |
| `runs/practice_d_numbers` | 兩支數字腳本的輸出（確定性） |

## 這份參考解答怎麼做出來的

1. **先寫原型要決定什麼**（[prototype/README.md](prototype/README.md) 第一段），再寫 `sched_prototype_fixtures.py`：挑 8 筆凍結輸出，卡片資料由腳本用 `zoneinfo` 與名錄算，不取自模型的 reply。
2. **原型草稿**：在 `/tmp` 開一個乾淨的專案目錄，只放 `.claude/skills/pm-prototype/SKILL.md`、`fixtures.json`、PM 寫的目的、PRD 第 1–8 節。配方 P 加 `--output-format stream-json --verbose --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits`；prompt 第一句「請用專案裡的 pm-prototype skill」，逐一列出輸入檔名（只用 Read 不能列目錄），並明說「你不能執行指令、PM 會用 Playwright 驗」。stream 裡有一次 `Skill` 呼叫。
3. **PM 定稿原型**：寫 `check_prototype.py`（`get_by_role` 斷言、內嵌假資料逐欄比對、assumptions 不得出現、鍵盤、320px），對定稿與草稿各跑一次並凍結。改了兩處，都來自草稿自己指出的盲點（見下一節）。
4. **交付文件、提案、試點**：PM 撰寫，沒有 Claude 草稿；數字全部由兩支新腳本算。

## 人改了什麼（摘要；逐條在各檔的審查紀錄）

| 產物 | Claude 做的 | PM 改的、決定的 |
|---|---|---|
| 原型 | 草稿一次交件：九個狀態、三個變體開關、Ch 37 的三個無障礙問題一開始就避開；回覆裡列出兩個盲點（卡片沒有資料時間；婉拒的放寬建議接不下去） | 照兩個盲點加 `fresh` 開關（PM 手填的資料時間，標明不是後端算的）與婉拒後「照建議改寫再試」；沒處理「每張卡都是對的，量不到主辦人會不會被錯的卡騙」，寫進 README |
| 交付文件 | （沒有草稿） | 卡片的理由由後端事實句組成，**不在 schema 加每個候選的理由欄位**（SH-C3）；PRD Q20 的提案「計算層一律收、表單層唯讀顯示」（SH-C4，阻擋項 SB-1）；**選定時一律向行事曆即時重查**，從驗證計畫的「中間結果才加」提前到第一版（SH-E05）；資料舊照算、加標示，但不寫進情境讓模型說明（SH-E04） |
| 提案 | （沒有草稿） | OPT-B 的 9 人週與它的價值都不算進來；價值只算「比填表省下的秒數」，沒量過，所以請求改成 Stage 0 先量；用自查三個最弱的數字代替財務主管挑戰（沒有跑），其中「每月 10,080 場會」換成 events.db 量得到的數就不回本 |
| 試點 | （沒有草稿） | 影子模式不預填表單，讓主辦人自己填的條件當答案；分派單位是租戶（同意與關閉開關在租戶層級）；決策表寫明「擴大的依據是 C-9 與 treatment 內的表現，不是主要指標」 |

## 和 NLB（Ch 23–27）的差異

| | NLB | SCH 的 AI 層（這一包） |
|---|---|---|
| 原型的卡片 | 模型的欄位＋房間設定；對方時區的時間由 PM 手填 | 全部由後端資料畫（當地時間、房間、理由）；模型只有 reply 與查詢條件；PM 手填的只有行事曆資料時間 |
| 原型草稿怎麼做 | 配方 P 直接寫（Ch 23，那時還沒有 skill） | pm-prototype skill；不開 Bash，沒有權限拒絕 |
| 交付文件的阻擋項 | schema 缺設備與時區欄位（B-1，擋小群體顯示） | OPT-B 收不收 AI 層的參數（SB-1，擋開工） |
| 提案的比較基準 | 現況 | 只有 OPT-B |
| 提案的 Stage 0 | 問業務續約金額 | 量「表單是不是瓶頸」（C-9 原型試用） |
| 試點量得出什麼 | 主要指標 +5 個百分點量得出，護欄量不出 | 主要指標也量不出合理的差；價值證據移到 Stage 0 |
| 試點的示範分析 | `events.db` 的模擬試點 | 沒有：排會沒有任何事件資料，也不借 NLB 的模擬 |

## 這一包沒做的

- **冷讀**（Ch 20、Ch 25 的做法）與**財務主管挑戰**（Ch 26）都沒跑：練習 D 的呼叫預算只有原型的 1 次 Opus。交付文件與提案各自寫了替代的自查，但那不等於做過；做這份練習時，建議至少對交付文件第 3、4 節冷讀一次。
- **原型沒有真人試用**；驗證計畫（練習 B）也還沒執行。prototype README 的「怎麼用它回答第一句的問題」全部是計畫。
- **原型的時機**：練習 B 的 poc-report 寫「重測前不做原型」。這裡的原型用的是凍結輸出、不呼叫模型，和 Ch 23 一樣不在那條限制內；練習 C 的 `runs/sched_analysis_v1` 也不是那次重測（PRD 2.3 的 C-6）。
- 沒有 axe 掃描，VoiceOver 未實測。

## 呼叫紀錄

| run | 種類 | 輪數 | 等值成本 | 權限拒絕 | Skill 呼叫 |
|---|---|---|---|---|---|
| `runs/practice_d/prototype` | 配方 P（claude-opus-5-5） | 8 | $1.7296326 | 0 | pm-prototype |
| `runs/practice_d_playwright` | 確定性（Playwright） | — | — | — | — |
| `runs/practice_d_numbers` | 確定性（腳本） | — | — | — | — |

沒有新的功能呼叫（配方 F）；原型的假資料取自練習 C 凍結的 `runs/sched_analysis_v1`。

## 重跑核對

在 `lab/` 底下：

```bash
uv run python scripts/sched_prototype_fixtures.py --check     # OK artifacts/practice-d/prototype/fixtures.json
uv run python scripts/sched_proposal_numbers.py --check       # OK artifacts/practice-d/proposal_numbers.json
uv run python scripts/sched_pilot_sample_size.py --check      # OK artifacts/practice-d/pilot_sample_size.json
uv run python artifacts/practice-d/prototype/check_prototype.py --shots /tmp/aipm/practice-d/shots   # 16 checks, 16 passed
```

模型輸出不要重新生成：原型草稿是 `runs/practice_d/prototype` 凍結的那一次。你自己用 skill 重跑會得到不同的 HTML，這是正常的；用同一支 `check_prototype.py` 檢查你的版本，看它在哪幾項和參考解答不同。
