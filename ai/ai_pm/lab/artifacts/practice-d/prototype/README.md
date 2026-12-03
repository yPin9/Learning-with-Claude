# 可點擊原型：AI 排會建議的 AI 層（練習 D）

**這個原型要幫我們決定一件事：主辦人看到候選時段卡（每位與會者的當地時間、會議室或純線上、為什麼列這個時段）時，能不能不回去私訊確認、直接點一個；沒有可行時段時，婉拒裡的放寬建議能不能讓他接著做下一步，而不是離開。**

（這一句在請 Claude 動手之前寫好，原文在 `runs/practice_d/prototype/input-README.md`。它對應[驗證計畫](../../practice-b/validation-plan.md)的「想要」「好用」兩條假設，也是 PRD 2.3 節 C-9 試用時的「一句話」示意版。）

> 狀態：PM 定稿（2026-12-03，練習 D）。起草：Claude 用 `pm-prototype` skill（`runs/practice_d/prototype/`，配方 P、claude-opus-5-5、Claude Code 2.1.333、`--output-format stream-json --verbose`、`--tools "Read,Write,Edit,Skill"`、`--permission-mode acceptEdits`；stream 裡有一次 `Skill` 呼叫；草稿原樣在 `runs/practice_d/prototype/workdir_after/index.html`）。PM 改了什麼見文末「審查紀錄」。
> 根據的是[練習 C 的 PRD v1.0](../../practice-c/prd.md) 第 1–8 節：卡片由後端資料畫、reply 只顯示一次、不顯示 assumptions、失敗退回 OPT-B。
> 寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。名錄、人名、忙碌資料全部是**合成**的。

## 檔案

| 檔案 | 內容 |
|---|---|
| `index.html` | 原型本體：單一 HTML 檔，純 HTML＋CSS＋原生 JS，不連任何外部資源，假資料內嵌 |
| `fixtures.json` | 假資料，由 `uv run python scripts/sched_prototype_fixtures.py` 從凍結輸出產生（`--check` 可核對），不要手改 |
| `check_prototype.py` | Playwright（Python 1.64.1）走過每個狀態、用 `get_by_role` 斷言、檢查內嵌假資料和 `fixtures.json` 完全相同、截圖 |
| `screenshots/` | `check_prototype.py` 產生的 15 張截圖 |

重跑（在 `lab/` 底下）：

```bash
uv run playwright install chromium        # 第一次；作者環境的 chromium 是 156.0.8078.4
uv run python scripts/sched_prototype_fixtures.py --check
uv run python artifacts/practice-d/prototype/check_prototype.py
open artifacts/practice-d/prototype/index.html       # macOS；或直接用瀏覽器開檔
```

作者的實跑輸出凍結在 `runs/practice_d_playwright/output.txt`（定稿版，16 項全過）與 `output_claude_draft.txt`（Claude 的草稿，13／16：沒過的三項都是 PM 後來加的東西）。重跑會覆寫 `screenshots/`，作者環境兩次的位元組完全相同；不想覆寫就加 `--shots /tmp/aipm/practice-d/shots`。

## 假資料從哪來

模型輸出全部來自 `runs/sched_analysis_v1`（配方 F、`claude-haiku-5-5`、`prompts/scheduler_v1.md`、candidates 情境、2026-12-03），一字不改；只挑確定性檢查與查詢條件檢查都通過的題目（原型要測的是「看卡片能不能決定」，不是「模型會錯在哪」，後者是練習 E）。

| case | 分層 | 在原型裡扮演 |
|---|---|---|
| SA07 | tz3 | **主要路徑**：台北、東京、倫敦三地，三個候選，台北只有使用者一人 → 純線上 |
| SA25 | room | 台北現場 4 人＋倫敦遠端 → 有視訊的 Tokyo 房，兩個候選 |
| SA22 | room | 使用者指定的 Seoul 房沒有視訊 → 改給 Tokyo 房並說明 |
| SA06 | tz3 | 台北、首爾、倫敦＋台北現場 2 人，整週只有一個候選 |
| SA08 | tz3 | 使用者明說晚上可以在家上線 → 工作時間外的候選 |
| SA14 | name | 追問：名錄裡有兩位 Ken |
| SA16 | noslot | 婉拒：首爾＋倫敦 Oliver 兩天內沒有共同上班時間，建議 Oliver 早一點上線 |
| SA18 | noslot | 婉拒：台北＋紐約完全沒有共同上班時間 |

卡片上的東西**不是模型輸出**：`fixtures.json` 的 `backend` 由 `sched_prototype_fixtures.py` 用 `zoneinfo` 與 `data/scheduler/directory.json` 算出每位與會者的當地時間、是否在工作時間內、房間規格、`online`（PRD 第 4 節的後端算法）、「為什麼列這個時段」的事實句。這就是 PRD 3.1「卡片由後端畫，不取自 reply」在原型裡的樣子。

## 畫面上哪些資訊不是來自 schema

| 畫面上的資訊 | 原型從哪拿 | 正式產品要從哪拿 |
|---|---|---|
| 每位與會者的當地時間、工作時間內外 | `backend.cards[].local_times` | 候選計算的 `card_facts`（[handoff.md](../handoff.md) SH-C2） |
| 「為什麼列這個時段」 | `backend.cards[].reasons`（後端事實句） | 同上。**schema 沒有每個候選的理由欄位**，模型只有一段 reply；交付文件決定不加欄位（SH-C3） |
| 行事曆資料時間（「12/02 13:50 更新」「超過 12 小時沒更新」） | `index.html` 裡的 `PROTOTYPE_ONLY`，**PM 手填** | 每人的 `synced_at`（handoff SH-E01、SH-E03、SH-E04）；合成資料沒有同步時間，12 小時也只是原型的佔位值，門檻待決（SH-Q01） |
| 系統理解的條件 | `model_output.query`、`attendees` | 同左（這是模型輸出，畫面上可改，PRD REQ-09.2） |

## 狀態與變體

所有狀態都能用 URL 直接打開並停住；頁面上方的「原型切換器（不是產品的一部分）」做同一件事。

| 狀態 | URL | 說明 |
|---|---|---|
| 空狀態 | `?state=empty` | 輸入框空白、三句「可以這樣講」 |
| 輸入（預設） | `?case=SA07` | 預填原句，按送出走正常流程 |
| 載入中（停住） | `?state=loading` | `role="status"` |
| 候選時段 | `?case=SA07&state=result` | suggest 的 case；條件、資料時間、說明、卡片 |
| 選定後 | `state=chosen` | 選第一張卡之後的成功畫面 |
| 追問 | `?case=SA14&state=clarify` | 回答後只顯示原型說明，不編第二輪 |
| 婉拒 | `?case=SA16&state=decline` | 條件＋照建議改寫再試＋改用表單 |
| 錯誤 | `state=error` | 任何 case；PRD 第 6 節第一列，`role="alert"` |
| OPT-B 表單 | `state=form` | 從追問、婉拒、修改條件打開會帶入條件；從錯誤打開是空白的 |

`result`、`clarify`、`decline` 會依 case 的 `action` 自動對到正確的畫面（草稿自己訂的規則，PM 保留）。

| 參數 | 關掉時 | 要比較什麼 |
|---|---|---|
| `local=off` | 卡片不列每位與會者的當地時間 | 當地時間（REQ-05）對「直接點」有沒有幫助 |
| `why=off` | 卡片不列「為什麼列這個時段」 | 後端事實句有沒有幫助 |
| `reply=off` | 不顯示「排會助理的說明」 | 主辦人做決定靠的是後端畫的卡，還是模型那段文字（Ch 23 的教訓：reply 會自己說出答案，量不到卡片本身） |
| `fresh=on｜stale｜off` | `off` 不顯示行事曆資料時間；`stale` 加「部分與會者超過 12 小時沒更新」 | 資料新不新會不會讓主辦人回去私訊確認（PM 加的，見審查紀錄） |

`delay` 控制載入中停留的毫秒數（預設 1200）。v1 在作者機器上用 `claude -p` 量到 p50 8.0 秒、p95 13.0 秒（`runs/sched_analysis_v1`）；拿去試用時設成 8000 或 13000，才不會讓原型比真的快。

## 怎麼用它回答第一句的問題

1. **直接點的比例**：受測者看 SA07、SA25、SA22、SA06 的卡片，每張問「你會直接選，還是先去問人？為什麼？」。一半的人看 `reply=off`，一半看 `reply=on`；`local`、`why` 另外兩兩比較。
2. **資料時間**：同一批卡片，`fresh=on` 與 `fresh=stale` 各看一次，看「舊了」會不會讓人改成先去問。
3. **婉拒之後**：SA16、SA18 各看一次，記受測者走哪一條：照建議改寫再試、修改條件、改用表單，或離開。原型只能記到「走了哪一條」，走下去之後的結果沒有凍結輸出。
4. **C-9 的完成時間**：同一組 4 場合成會議，一半的人用這個原型（`delay` 設成實測值），一半用 OPT-B 表單示意版（**還沒做**，Stage 0 要另外準備）。
5. 以上都是**計畫，沒有執行**：沒有真人受測者、沒有試用結果。

## 刻意不做的

| 不做 | 理由 |
|---|---|
| 呼叫模型 | 原型要回答的是「看卡片能不能決定」；接上模型，每個受測者看到的卡片都不一樣，不能比 |
| 後端重驗沒過、改顯示 OPT-B 清單的退路（PRD 第 6 節、PD-11） | `runs/sched_analysis_v1` 的 40 筆一筆都沒被後端擋下，不為這個狀態編一筆輸出 |
| 選定時重查沒過（「這個時段剛剛不能用了」）、「沒有可行區段而且呼叫失敗」的固定文案 | 沒有對應的假資料；畫面和錯誤狀態類似 |
| 追問第二輪、婉拒後改寫的結果 | 沒有凍結的第二輪輸出 |
| OPT-B 的計算、OPT-B 表單示意版的完整流程 | OPT-B 還沒做；表單按「找時段」只顯示原型說明 |
| `assumptions` | PRD 3.2：結果畫面只有卡片、reply、查詢條件 |
| 錯的候選卡 | 挑的 case 全部通過檢查；「卡片看起來對、其實錯」的情況（例如資料舊）只能用 `fresh=stale` 示意。這是草稿自己指出的盲點，見審查紀錄 |
| 無障礙的 axe 掃描與 VoiceOver | 這一輪只做了 Playwright 的角色斷言、鍵盤走查與 320px 寬檢查；axe 沒跑（Ch 37 的做法可以照搬），VoiceOver 未實測 |

## 已知限制

- 輸入框打什麼都會回這個 case 的凍結輸出；試用時請受測者不要改句子。
- 畫面上的 reply 只通過了確定性檢查（含長度與查詢條件），文字品質沒有人判過：例如 SA08 寫「外部參加者沒有，所以這些時段都已確認 Emma 和 Jake 有空」、SA07 寫「12/15 只有 30 分鐘空檔」（算不算透露別人何時忙，是練習 E 的評審判準要回答的）。原型照原文顯示，不潤飾。
- 日期輸入框用瀏覽器原生元件，顯示格式跟著作業系統的地區設定。
- 內嵌的假資料保留了 `role_in_prototype`，看原始碼的人會看到每個 case 的用途；只拿畫面試用不受影響（切換器不列它，`check_prototype.py` 有斷言）。
- SA08 的條件裡有工作時間外的例外，OPT-B 表單沒有對應欄位，畫面上以說明文字帶過（PRD Q20，交付文件 SH-C4 的提案是表單層唯讀顯示）。

## 審查紀錄

Claude 的草稿一次交件（8 輪、0 次權限拒絕、等值成本 $1.7296326，`runs/practice_d/prototype/MANIFEST.json`）。prompt 明說它不能執行指令，所以這次沒有 Ch 23 那 7 次 Bash 被擋；它在回覆裡照實說「沒開過瀏覽器」，並列了 12 項建議 PM 檢查的項目，PM 的 `check_prototype.py` 收了第 1～10 項與第 11 項的鍵盤走查，沒收 axe 掃描（第 12 項是 locator 寫法的提醒）。草稿對 `check_prototype.py` 跑 16 項過 13 項，沒過的三項測的都是 PM 後來加的東西；內嵌假資料和 `fixtures.json` 完全相同，reply、question 一字未改。

PM 改了什麼：

1. **加 `fresh` 開關與「行事曆資料」區塊。** 依據是 Claude 回覆裡的盲點 1：卡片上沒有資料更新時間，主辦人無從判斷「有空」有多新，可是同步延遲正是讓人回去私訊確認的原因（FB-56；驗證計畫最危險的假設）。草稿照 prompt 的規定「不自己編」而沒放，PM 決定放一個手填的原型值、在頁尾與本頁寫明不是後端算的，因為不放就測不到這個問題。12 小時是佔位值，不是門檻（交付文件 SH-Q01 待決）。
2. **婉拒畫面加「照建議改寫這句話」與「再試一次」。** 依據是盲點 2：SA16、SA18 的放寬建議都是「某人在工作時間外配合」，可是 OPT-B 表單沒有例外欄位、原型也沒有第二輪，主辦人照建議做下一步時原型只會停住，量不到「接著做還是離開」。加了之後至少能記到受測者走了哪一條；送出後只顯示原型說明，不編結果。
3. **保留草稿自己訂的規則**：`result`／`clarify`／`decline` 依 case 的 `action` 自動對到正確畫面；「候選 1／3」的編號；`reply=off` 只作用在候選畫面（追問、婉拒的 reply 是唯一的說明）。三者都合理，寫進本頁。
4. **沒有改的**：版面、文案、無障礙寫法照 Claude 的版本。prompt 事先列了 Ch 37 在 NLB 原型抓到的三個問題（橫幅不要 sticky、換畫面焦點移到標題、320px 不能左右捲），草稿三個都避開了，`check_prototype.py` 驗了後兩個。
5. **盲點 1 的另一半沒有處理**：挑的 case 全部通過檢查，原型看不出「主辦人直接點，是因為卡片資訊夠，還是因為每張卡本來就沒問題」。要測就得手做一張「看起來對、其實錯」的卡（例如某人其實已經忙了），那張就是 PM 編的，不是模型輸出；這一輪沒做，留給試用設計決定（和 Ch 23 README 對時區錯卡的處理一樣）。
