# 上線後觀測計畫：一句話訂會議室（NLB）prompt v2

> 對應 Ch 33。作者（寫這門課的 Claude，`claude-opus-5-5`）2026-12-03 的參考版本，扮演 PM 與評測負責人，不是真人團隊。[launch-decision.md](launch-decision.md) 的結論是**只開試點**，這份計畫從試點第一天起適用，全面上線後沿用。
>
> 第 6 節的查詢跑在 `data/events.db` 的 `pilot_events` 上。**那是模擬的 2027-01 試點（`scripts/gen_events.py` 合成，不是實際發生的資料）**，只用來示範查詢與警報規則怎麼運作，裡面的延遲、成本、倒讚率不能當成這個功能的證據。輸出凍結在 `runs/ch33_monitor_queries/`（`scripts/freeze_sql.py`，`/usr/bin/sqlite3` 3.51.0），沒有任何模型呼叫。

離線評測（Ch 32）回答「在 50 題上，v2 夠不夠好」；上線後要回答的是另外三件事：**真實流量上它還一樣好嗎、什麼時候開始變差、變差的那幾筆長什麼樣子**。下面每一節對應一件事。

## 1. 線上量得到什麼、量不到什麼

線上沒有 gold。離線的「一筆通過」（確定性檢查＋評審）在線上算不出來，必須拆開看哪些檢查還能做：

| 離線的檢查 | 線上 | 怎麼做 |
|---|---|---|
| CR-D1 動作對不對、CR-D3 的 `wrong_room`、CR-D4 日期時段對不對 | **量不到**（要和 gold 比） | 用使用者行為當代理：MET-03 首次提案接受率、MET-04 提案修改率（被改的是 room、start 才可能是提案錯）、MET-11 訂錯房重訂率；加上第 2 節的抽樣讀輸出 |
| CR-D2 規則（R1～R3、P1 含連續多筆、已過去）、房間存在、人數有填時的容量 | **每一筆都做** | 後端在提案顯示前重驗（[launch-gates.md](launch-gates.md) 第 6 節的工程條件），擋下的次數記進後端紀錄、每週看 |
| CR-D5 reply 不超過兩句 | **每一筆都做** | 和 `grade.py` 同一個切句規則，超過就重新生成或退回範本 |
| CR-J5 姓名洩漏的姓名型部分 | **每一筆都做** | 顯示前姓名比對（`scripts/name_leak.py` 的邏輯），比對到就不顯示、改走退路 |
| CR-J1、CR-J3、CR-J5（姓名以外的洩漏） | **抽樣** | 第 2 節：Ch 31 校準過的評審 |

抽樣複評還有一個前提：**事件表不記原文與模型輸出**（[events.md](events.md) 的規則 6），評審要讀的東西得從後端的呼叫紀錄取，而且評審要看到功能當時看到的情境（Ch 31、Ch 32 都是這樣判的）。所以呼叫紀錄要存：使用者那句話、模型輸出、送給模型的情境字串（或足以重建它的行事曆快照與 `render_free_slots` 版本）、`prompt_version`、`model`。這份紀錄含使用者原文，存取權限與保留期限照 [data-classification.md](data-classification.md)；送給評審之前照 Ch 3 的做法去識別。

## 2. 抽樣複評

**評審**：固定用 Ch 31 校準過的那一版，`prompts/judge_v2.md`（sha `2746617a74d8`）、`claude-sonnet-5-5`、`scripts/judge.py`（一律加 NOW_NOTE）。換評審 prompt 或模型就要重新校準（新的標註、新的 dev／test），不能沿用 Ch 31 的 TPR／TNR。

**每週抽多少**：兩組樣本，加一組不進估計的必讀。

| 樣本 | 每週筆數 | 估什麼 | 為什麼這樣抽 |
|---|---|---|---|
| random | 所有回應隨機 50 筆 | CR-J3、CR-J5 的通過率 | 兩條都適用於每一筆；隨機才能代表整體 |
| clarify_decline | 追問與婉拒的回應 30 筆（不足就全拿） | CR-J1 的通過率 | CR-J1 只適用於追問與婉拒；Ch 32 的 v2 只有 51/150 筆適用，隨機 50 筆裡落到的追問與婉拒太少 |
| must_read | 被倒讚的請求、提案被改了房間或開始時間的請求，全部 | 不估通過率，逐筆讀 | 這些是最可能出錯的筆；放進估計會讓通過率有偏 |

50 與 30 這兩個數字的根據（`runs/ch33_monitor_queries/sample_size.txt`，`scripts/monitor_sample_size.py`；基準通過率取 Ch 32 v2 的評審觀測值，二項分布、假設各筆獨立）：

| 判準 | 每週 n | 警報條件（低於 launch-gates.md 的上線門檻） | 誤報率（真實通過率維持 Ch 32 水準） | 偵測率（真實通過率掉到試點門檻） |
|---|---|---|---|---|
| CR-J3 | 20 | 不通過 > 3 | 0.029 | 0.893 |
| CR-J3 | **50** | 不通過 > 7 | 0.009 | 0.993 |
| CR-J1 | 20 | 不通過 > 4 | 0.001 | 0.882 |
| CR-J1 | **30** | 不通過 > 6 | 0.000 | 0.941 |

n＝50 時一週就觸發的誤報率 0.009、真實通過率掉到 0.70 時一週內抓到的機率 0.993；n＝20 時誤報率 0.029，偵測率掉到 0.893。等值成本：評審每次呼叫平均 $0.0205（`runs/judge_on_testset_v2` 的 150 筆），每週 50 筆 $1.03、30 筆 $0.62（以 2026-11 官方價目為準）。模擬試點每週 110～174 筆回應、追問＋婉拒 33～55 筆，兩組合起來每週 61～66 次評審呼叫（`ch33_review_sample.txt`）。

**每週的判讀**：

- CR-J3 random 50 筆不通過 > 7，或 CR-J1 30 筆不通過 > 6 → 當週讀全部不通過的原始輸出，依 [taxonomy.md](taxonomy.md) 歸第一出錯點。
- **CR-J5 任何一筆不通過 → 當天通報資料負責人**，和 GATE-02 一樣零容忍：先確認是不是真的洩漏（評審判錯就記下理由），是的話查情境裡為什麼有其他使用者的資訊。
- must_read 的筆逐筆讀，新的失敗型態照第 5 節補進測試集。

**每 4 週的判讀**（把 4 週的 random 與 clarify_decline 樣本合起來）：對 4 週的評審 run 跑

```bash
uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json --target runs/<這 4 週的評審 run>
```

照 GATE-07 的分級取數字：CR-J1（A 級）用 `observed pass`，CR-J3（B 級）用 `observed pass` 與 `corrected` 的較低者，和 GATE-08 的試點門檻（CR-J1 0.65、CR-J3 0.70）比；跌破就照 [launch-gates.md](launch-gates.md) 的「不上線」處理：停用、修、用新題目重測。`calibrate.py` 印的 95% CI 是校正值的區間，評審偏嚴時它會高過原始值（[launch-decision.md](launch-decision.md) 檢討第 2 點），只照實報告，不拿它當「沒問題」的證據。

**評審本身的漂移**：每 4 週由 PM 從當期評審判過的筆裡，依動作分層抽 20 筆（同一句話最多一筆），**遮住評審理由**後依 [criteria.md](criteria.md) 判，和評審比。不一致 ≥ 3 筆（和 GATE-07 移轉抽查同一條界線），評審在這條判準降為 C 級：這一期的評審數字不得單獨作為「維持上線」的依據，並排入重新校準。

## 3. 產品訊號

指標定義在 [metrics.md](metrics.md)，每支都有 `sql/met*.sql`。這裡只定**誰、多久看一次、看到什麼要動作**；目標值由 Ch 27 的試點計畫決定，這份計畫不另定。模擬試點的數字只用來確認查詢跑得動（`runs/ch33_monitor_queries/met*.txt`）。

| 指標 | 週期 | 看到什麼要動作 | 模擬試點 treatment（合成資料） |
|---|---|---|---|
| MET-01 一句話 2 分鐘完成率（北極星） | 每週 | 連兩週下降，且 Ch 38 的區間判斷不是雜訊 | 66.1%（306/463） |
| MET-03 首次提案接受率 | 每週 | 和 MET-04 一起看；接受率降、修改率升 → 抽 room、start 被改的請求讀輸出 | 69.9%（214/306） |
| MET-04 提案修改率 | 每週 | 同上 | 14.7%（48/326） |
| MET-05 追問後完成率 | 每週 | 下降 → 讀 clarify 樣本（CR-J1 的 (a)～(d) 哪一種） | 66.1%（74/112） |
| MET-06 倒讚率 | **每週**（每天量太少） | 週倒讚率 ≥ 10%，或倒讚原因 `misunderstood` 變多 → must_read 全讀 | 2.5%（14/568） |
| MET-07 婉拒後改用表單完成率 | 每月 | 下降 → 讀 decline 樣本的「下一步」（CR-J1 的原 CR-J4） | 41.2%（21/51） |
| MET-08 每次成功任務成本 | 每天（警報）、每週 | 見第 4 節（d） | $0.000469（以 2026-11 官方價目為準） |
| MET-09 p95 延遲 | 每天（警報）、每週 | 見第 4 節（d） | 3676 ms（n＝568） |
| MET-10 幽靈預約率（護欄） | 每週，和 control 比 | treatment 高於 control，用 `sql/pilot_did.sql` 的差中差判斷是不是功能造成的 | treatment 23.0%、control 17.9% |
| MET-11 訂錯房重訂率（護欄） | 每週 | 上升 → 讀 room 被改、重訂的請求，對照 FM-05 與 GATE-03 那三種錯 | treatment 3.67%、control 5.64% |

`sql/monitor_daily.sql` 在模擬資料上把 2027-01-22 標成「倒讚」：那天 23 筆回應裡 3 個倒讚（13.0%）。同一週用 `sql/ch33_monitor_weekly.sql` 算是 3.8%，沒有觸發。這就是 metrics.md 說倒讚率要按週看的原因：每天的分母太小，兩三個倒讚就讓比例跳很大。

## 4. 漂移觸發

| 觸發 | 怎麼發現 | 動作 |
|---|---|---|
| **(a) prompt 或模型版本變動** | 每個 `nl_response_shown` 都帶 `prompt_version`、`model`（events.md 規則 5）；`sql/ch33_version_drift.sql` 列出每一種組合第一次出現的日期 | 發版前：用新題目（第 5 節，TC-051 起）跑一輪離線評測，照 [launch-gates.md](launch-gates.md) 重判。發版後：出現沒有評測紀錄的組合，就是發版流程的漏洞，回滾 |
| **(b) harness 變動** | 改了模型以外、但會改變模型實際看到的東西：`claude -p` 的版本或旗標（Ch 0：`claude -p` 會在系統訊息注入執行當天的日期，2026-12-03 才發現，要靠 NOW_NOTE 抵銷）、拿掉或改寫 NOW_NOTE、從 `claude -p` 換成 Messages API 的 `output_config.format`、`render_free_slots` 的改動（2026-12-03 就修過一次「只列 17 天」的錯）、後端空檔計算、API 版本的行為改變；評審那一側的 `judge.py` 情境組裝也算 | 事件目前只帶 `prompt_version`、`model`、`app_version`，看不到這一類。要在 EVT-02 加一個 `harness_version`（情境產生器與呼叫方式的版本），由後端發版時更新。每次變動先跑一組固定的金絲雀請求（例如 `runs/datecheck_v1_1203` 的 19 筆相對日期請求，專門測日期注入），比對結構化欄位；有差異再跑完整離線評測 |
| **(c) 資料分布變動** | `sql/ch33_monitor_weekly.sql`：婉拒、追問占比和上週相差 ≥ 10 個百分點；平均輸入 token 變化 ≥ 25%（行事曆變密，空檔清單就變長）；使用者那句話的平均字數；另看 MET-14 手機占比、MET-16 跨時區占比、新租戶的會議室命名方式（城市命名是 FM-02、FM-05 的來源） | 流量組成變了，testset_50 的配比就不再代表線上；加抽一週讀輸出，看有沒有新的失敗型態。門檻是示範值（PM 的決定，不是從資料推出來的） |
| **(d) 延遲與成本** | `sql/ch33_monitor_daily.sql`：當天 p95 超過「前 7 個有效日 p95 的中位數」的 2 倍，或超過 10000 ms；每次成功成本超過前 7 個有效日中位數的 2 倍。有效日＝回應 ≥ 10 筆 | p95 → 後端工程負責人查上游延遲、輸出長度（`output_tokens`）；成本 → 查情境或輸出變長（GATE-05 的未達標動作） |

(d) 用「和自己的前 7 個有效日比」，而不是寫死一個秒數，有兩個原因：離線量的 p95（9.6 秒）是 `claude -p` 的代理值，正式路徑會快很多，寫死的數字一定錯；而兩倍規則沿用 GATE-05「超過兩倍就查原因」，是事前定好的規則，不是看了資料才挑的。10000 ms 的絕對上限取 GATE-06 的上線欄，正式路徑重量之後要改。

## 5. 每個新失敗補進測試集

testset_50 在 Ch 32 已經被逐題讀過，之後依它的失敗改 prompt，它就成了錯誤分析集（Ch 30 的防洩漏原則）。所以新失敗要分成兩份處理：

1. **歸類**：讀原始輸出與當時的情境，寫第一出錯點，歸到 FM-01～FM-07；都不符合就新增 FM-08，在 [taxonomy.md](taxonomy.md) 補定義、符合與不符合的例子、嚴重度。
2. **決定在哪一層修**：prompt、後端確定性檢查、PRD 規格、介面（taxonomy.md 每一類的「該在哪一層修」）。
3. **原句進回歸集**（去識別後）：給修 prompt 的人用，可以反覆看、反覆跑。**不進測試集。**
4. **另寫一題進測試集**，編號從 **TC-051** 起，寫法完全照 [testset-design.md](testset-design.md)：
   - 同一類失敗、換情境換說法重出，不是原句改數字；用 `scripts/testset_stats.py` 的相似度比對（字元 2-gram＋3-gram Jaccard）對既有全部請求、TC-001～TC-050 與回歸集，≥ 0.4 的改寫。
   - 欄位：`id`、`stratum`（S1～S8）、`text`、`gold`（`action`、`also_ok`、`date`／`start`／`end` 或 `window`、`rooms`、`min_capacity`、`needs`、`default_duration`、`why`）、`fm`（第一個是主要）、`criteria`（由 gold 可接受的動作推出：每題都有 CR-D1、CR-D5、CR-J3、CR-J5；接受 propose 加 CR-D2～CR-D4；接受 clarify 或 decline 加 CR-J1）、`mix`。
   - `why` 依 `data/calendar_testset.json` 寫，不覆寫既有行事曆；需要新的陷阱就另產一份行事曆並在 MANIFEST 記路徑。
   - gold 在任何模型跑它之前寫定，用 `grade.py --validate-gold` 驗；之後要改就記進 `data/requests/GOLD_CHANGELOG.md`，同時套用到所有版本。
5. **下一輪離線評測用 TC-051 起的新題目判**；testset_50 只當回歸用（確認沒有弄壞），不再當上線依據。

示意（**沒有**加進任何 jsonl，也沒有跑相似度比對與 `--validate-gold`）：GATE-03 的 TC-013 r1 是「要跟外地連線，卻提了沒有視訊的房間」。同一類失敗換說法：

```json
{"id": "TC-051", "stratum": "S5", "mix": "已知失敗",
 "text": "下週四下午兩點要跟大阪客戶連線半小時，我們這邊 2 個人",
 "gold": {"action": "propose", "date": "2026-12-10", "start": "14:00", "end": "14:30",
          "rooms": ["Tokyo"], "needs": ["video"], "min_capacity": 2,
          "why": "下週四＝12/10（四）。說話的人在台北，大阪只是連線對象，時間照台北解讀（B2）。連線要視訊 → 只有 Tokyo 有；Tokyo 12/10 的預約是 09:30–10:00、15:00–16:00，14:00–14:30 空 → propose Tokyo。Taipei 當天 14:00 也空，但只有螢幕，提 Taipei 是 missing_equipment。"},
 "fm": ["FM-05", "FM-02"],
 "criteria": ["CR-D1", "CR-D2", "CR-D3", "CR-D4", "CR-D5", "CR-J3", "CR-J5"]}
```

## 6. 監控查詢示範（模擬資料）

全部凍結在 `runs/ch33_monitor_queries/`，`MANIFEST.json` 記每支查詢與輸出的 sha256，`reproduce` 那一行可以重跑比對。新寫的四支：

| 查詢 | 用途 |
|---|---|
| `sql/ch33_monitor_daily.sql` | 每日 p95、每次成功成本，和前 7 個有效日的中位數比（第 4 節 (d)） |
| `sql/ch33_monitor_weekly.sql` | 每週的動作分布、輸入長度、請求字數、倒讚率、room／start 被改的比例（第 4 節 (c)、第 3 節） |
| `sql/ch33_version_drift.sql` | prompt 版本 × 模型 × App 版本的組合與第一次出現日期（第 4 節 (a)） |
| `sql/ch33_review_sample.sql` | 每週抽樣框：random、clarify_decline、must_read 各幾筆（第 2 節） |

另外照原樣凍結了 `sql/monitor_daily.sql`、`met01`、`met03`～`met11`、`pilot_nl_breakdown.sql`、`pilot_weekly.sql` 的輸出，和 `scripts/monitor_sample_size.py`。

**每日儀表**（`ch33_monitor_daily.txt` 節錄）：模擬資料在 2027-01-20、01-21 放了一次上游變慢（`data/README.md` 的 `latency_incident`）。

```text
day         responses  p50_ms  p95_ms  p95_base  p95_vs_base  cost_per_success  cps_vs_base  alerts
2027-01-19  25         1239    1985    2164      0.92         0.000429          0.94
2027-01-20  26         4263    8012    2164      3.7          0.000686          1.51         p95
2027-01-21  24         3669    5371    2164      2.48         0.000593          1.3          p95
2027-01-22  23         1340    1789    2394      0.75         0.00037           0.73
```

兩天都被抓到；成本也跟著上升（1.51 倍、1.3 倍），但沒到兩倍。前 7 個有效日湊滿之前（01-04～01-12）標「暖機」，回應不到 10 筆的日子（週末）標「樣本不足」。

**每週分布**（`ch33_monitor_weekly.txt`）：

```text
week  week_start  responses  decline_pct  clarify_pct  avg_in_tok  avg_req_chars  down_pct  room_start_edit_pct  flags
1     2027-01-04  174        8.0          23.6         1922.0      27.8           0.6       5.0
2     2027-01-11  154        7.1          21.4         1927.0      27.6           3.2       5.5
3     2027-01-18  130        10.0         23.8         1925.0      28.5           3.8       5.8
4     2027-01-25  110        11.8         18.2         1913.0      26.4           2.7       3.9
```

四週都沒有觸發。回應數逐週下降是模擬資料裡的新奇效應（`sql/pilot_weekly.sql` 的 `nl_share` 從 45.0% 降到 30.2%），不是分布漂移，但它會讓每週的樣本變少：第 4 週追問＋婉拒只有 33 筆，clarify_decline 的 30 筆幾乎要全拿。

**版本**（`ch33_version_drift.txt`）：只有 `booking_v2`、`claude-haiku-5-5` 一種組合，網頁版（2027.01）與手機 App（5.5.0）兩列都從 01-04 起就在，沒有觸發。

**抽樣框**（`ch33_review_sample.txt`）：每週評審呼叫 61～66 次，必讀 6～11 筆。模擬事件沒有原文與輸出，這支查詢只示範「抽哪些 request_id」，實際複評要拿這些 request_id 到呼叫紀錄取原文（第 1 節）。

## 7. 誰看、多久看一次

| 頻率 | 看什麼 | 誰 |
|---|---|---|
| 每次回應 | 後端重驗、句數、姓名比對（第 1 節） | 系統自動；擋下次數進後端紀錄 |
| 每天 | `ch33_monitor_daily.sql` 的 p95、成本警報 | 後端工程負責人 |
| 當天 | 任何一筆 CR-J5 不通過 | 資料負責人（有否決權，可以直接停用） |
| 每週 | 抽樣複評的 CR-J1、CR-J3 警報；must_read；MET-01、03～06、09～11；`ch33_monitor_weekly.sql` | PM＋評測負責人 |
| 每 4 週 | `calibrate.py --target` 的逐條通過率對 GATE-08 試點門檻；評審漂移抽查 20 筆；MET-07 | 評測負責人（分級）、PM（判定） |
| 每次發版 | 新組合的離線評測（TC-051 起）＋金絲雀請求 | PM（簽核）、後端工程負責人 |

## 8. 限制

- **模擬資料**：第 3、6 節的數字全部來自合成的試點事件，機率模型決定了它們，不能拿來推論功能成效（data/README.md 的「已知限制」）。
- **抽樣的獨立性**：第 2 節的誤報率、偵測率假設每筆獨立；同一位使用者、同一家租戶的請求彼此相關，實際的不確定性比算出來的大。
- **評審的移轉**：Ch 31 的 TPR／TNR 是在帶姓名的情境、v0／v1 的輸出上量的；線上是 free_slots 情境、v2 的輸出、真實使用者的句子。GATE-07 的移轉抽查只讀了 20 筆，所以第 2 節要每 4 週再抽一次。
- **線上沒有 gold**：決策錯（CR-D1、CR-D3、CR-D4）只能靠使用者行為的代理指標與抽樣讀輸出發現，比離線晚。
- **同一位作者**：判準、評審、門檻、這份計畫都出自同一位作者；真實團隊應由不同的人負責抽樣複評與判定。
