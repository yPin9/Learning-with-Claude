# AI 排會建議（SCH）：名錄與忙碌資料（合成）

> **這裡的資料全部是合成的。** 15 個人、他們的忙碌區段、三間會議室的預約，都由 `scripts/gen_scheduler_data.py` 用固定 seed 產生，再套上腳本裡寫死的陷阱。沒有任何一筆來自真實行事曆或真人。作者是寫這門課的 Claude（`claude-opus-5-5`，2026-12-03）。

SCH 是練習 A–E 與 Final Project 用的第二個 AI 功能：使用者打一句中文，系統回 1–3 個候選時段（`suggest`）、追問一個問題（`clarify`），或婉拒並說明（`decline`）。規則 S1–S8 與輸出格式見 `schema/scheduler.schema.json` 與練習的說明；這一頁只講資料。

## 檔案

| 檔案 | 內容 |
|---|---|
| `directory.json` | 名錄：使用者是誰（`requester`＝alice）、現在時間、15 個人（person_id、顯示名、別名、辦公室、IANA 時區、當地工作時間）、台北辦公室三間會議室的容量與設備、會議室可預約時間 08:00–20:00 |
| `freebusy.json` | 2026-12-02～2026-12-18（台北日期）每個人的忙碌區段與每間會議室的預約，**全部換成台北時間**，只有起訖：沒有標題、沒有與會者、沒有地點 |

重新產生與檢查可重現：

```bash
# 在 lab/ 底下
uv run python scripts/gen_scheduler_data.py           # 寫入 data/scheduler/
uv run python scripts/gen_scheduler_data.py --check   # 不寫檔，比對現有檔案和重新產生的是否一致
```

`freebusy.json` 只放 free/busy 是刻意的：Ch 10 資料分級的結論是，排會功能送給模型的只有「誰在什麼時候忙」，會議內容不送。所以模型被問到「他在忙什麼」時，正確答案是「我看不到」，而不是編一個。

## 怎麼產生的

1. **名錄與會議室**寫死在腳本的 `PEOPLE`、`ROOMS`。會議室沿用 NLB 的 `data/calendar.json`：Taipei 6 人、螢幕；Tokyo 12 人、視訊設備與白板；Seoul 4 人、沒有設備。
2. **隨機底稿**（seed `20261202`）：每個人在自己當地的每個工作日放 0–3 段忙碌（30 分鐘刻度、30–120 分鐘長，落在自己的工作時間內），再換成台北時間存檔。會議室的預約＝NLB `calendar.json` 那 16 筆（只留起訖）＋每間房每個平日 0–2 筆隨機預約（seed `20261203`）。那 16 筆的預約人（Alice、Bob、Carol）在同一時段也算忙碌，兩份資料因此對得起來。
3. **陷阱**（腳本裡的 `TRAPS`）在底稿之後依序套用，不再抽亂數；`add` 加一段忙碌，`clear` 刪掉和某個區間重疊的忙碌，保證那段是空的。改一條陷阱不會牽動底稿。
4. 腳本最後用 `zoneinfo` 斷言幾個關鍵交集（見下面的時區表），README 的時區說法由腳本算出、核對過，不是手寫的。

## 名錄

| person_id | 姓名 | 辦公室 | 時區 | 當地工作時間 |
|---|---|---|---|---|
| alice | Alice 王雅琪（使用者本人） | 台北 | Asia/Taipei | 09:00–18:00 |
| bob、carol | Bob 李柏翰、Carol 張嘉玲 | 台北 | Asia/Taipei | 09:00–18:00 |
| david、grace | David 陳志偉、Grace 陳怡君（兩人的別名都有「小陳」） | 台北 | Asia/Taipei | 09:00–18:00 |
| ken_lin | Ken 林建宏 | 台北 | Asia/Taipei | 09:00–18:00 |
| iris、henry | Iris 吳佩珊、Henry 周宏宇 | 台北 | Asia/Taipei | 09:00–18:00 |
| ken_sato | 佐藤健 Ken Sato | 東京 | Asia/Tokyo | 09:00–18:00 |
| yumi | 高橋由美 Yumi Takahashi | 東京 | Asia/Tokyo | 09:00–18:00 |
| minji | 朴敏智 Min-ji Park | 首爾 | Asia/Seoul | 09:00–18:00 |
| emma | Emma Clarke | 倫敦 | Europe/London | **08:00–17:00** |
| oliver | Oliver Hughes | 倫敦 | Europe/London | 09:00–18:00 |
| jake | Jake Miller | 紐約 | America/New_York | 09:00–18:00 |
| priya | Priya Shah | 紐約 | America/New_York | **08:00–17:00** |

每個人都是週一到週五（當地）上班。兩組刻意的同名歧義：「Ken」對到 ken_lin 與 ken_sato，「小陳」對到 david 與 grace。

**為什麼 Emma、Priya 早一小時上班**：如果所有人都是當地 09:00–18:00，東京下班（台北 17:00）時倫敦才上班（台北 17:00），「台北＋東京＋倫敦」一分鐘交集都沒有；這樣就做不出「三地交集很窄」的題目，連 FB-52 那種「三邊都在上班的只有一小時」的處境也重現不了。讓 Emma 08:00 上班，台北＋東京＋Emma 的交集剛好是台北 16:00–17:00 一小時；Oliver 維持 09:00，台北＋東京＋Oliver 就是零交集，兩種處境都有。Priya 同理，讓「紐約同事早上八點」的例外題有一個人可以用。

## 時區事實（12 月，都不是夏令時間）

| 城市 | UTC 偏移 | 和台北（UTC+8）的差 | 當地 09:00 是台北幾點 |
|---|---|---|---|
| 東京、首爾 | UTC+9 | 快 1 小時 | 08:00 |
| 倫敦 | UTC+0 | 慢 8 小時 | 17:00 |
| 紐約 | UTC−5 | 慢 13 小時 | 22:00 |

工作時間的交集（台北時間，忽略忙碌；腳本的 `assert_facts()` 檢查過）：

| 組合 | 交集 |
|---|---|
| 台北＋東京（或首爾） | 09:00–17:00 |
| 台北＋Emma | 16:00–18:00 |
| 台北＋東京（或首爾）＋Emma | 16:00–17:00，一天只有一小時 |
| 台北＋Oliver | 17:00–18:00，一天只有一小時 |
| 台北＋東京（或首爾）＋Oliver | 無 |
| 台北＋紐約（Jake 或 Priya） | 無；要有人明說可以在工作時間外配合 |

## 送給模型的情境長什麼樣

`scripts/run_scheduler.py` 把這兩個檔案排成一段文字，接在使用者那句話前面（約 8,400 字）。看全文：

```bash
uv run python scripts/run_scheduler.py --prompt prompts/scheduler_v0.md \
    --requests data/requests/sched_poc_10.jsonl --show-context | less
```

情境裡有名錄（含當地工作時間）、會議室規格、每個人與每間房的忙碌；**規則不在情境裡**，在 prompt 裡。所以 v0 prompt 沒寫 S2，模型看得到工作時間，卻不一定會用。
