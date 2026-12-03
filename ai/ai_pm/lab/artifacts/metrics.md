# 指標字典（MET）：一句話訂會議室

作者的參考版本（Ch 18 的參考答案）。章節會教怎麼一列一列寫出來；這裡給你對答案。

- 每個指標的「來源事件」指向 [events.md](./events.md) 的 EVT 編號；每個 EVT 的「對應指標」也指回這裡。
- 每個指標都有一支 SQL（`sql/met*.sql`），可以直接在 `data/events.db` 上跑。基準值就是那支 SQL 在基準期（2026-09-01～11-30）算出來的數字，不是手填的；資料庫是**合成資料**，生成方式見 [data/README.md](../data/README.md)。
- 功能還沒上線，基準期沒有任何 `nl_` 事件，所以只量得到一句話的指標，基準值一律寫「上線後才有」。
- 檢查：`uv run python scripts/trace.py metrics`（實作在 `scripts/trace_metrics.py`）會核對每個 MET 引用的 EVT 都存在、對應的 SQL 跑得出數字、這裡寫的基準值和 SQL 算出來的一致。所有基準數字連同算出它的 SQL 檔名，整理在 [baseline_numbers.json](./baseline_numbers.json)（由 `uv run python scripts/trace.py metrics --write-baseline` 產生，不要手改）。

## 怎麼讀這份字典

四種類型，各管一件事：

| 類型 | 回答的問題 | 本字典 |
|---|---|---|
| 北極星 | 這個功能有沒有替使用者把事情做成 | MET-01，以及兩組都算得出的對照版 MET-02 |
| AI 品質訊號 | 模型的輸出好不好（從使用者的行為看出來） | MET-03～MET-07 |
| 護欄 | 為了北極星，有沒有把別的東西弄壞 | MET-08～MET-11 |
| 診斷 | 北極星或護欄變了，是哪裡變了 | MET-12～MET-16 |

SQL 的輸出約定：每一列是一個「期間 × 組別」，欄位依序是 `period`（`baseline`／`pilot`）、`arm`（基準期是 `all`，試點期是 `treatment`／`control`）、比例類的 `numerator` 與 `denominator`（分布類改成 `n`），最後是 `value`；有些查詢在 `value` 之後還附了對照欄。比例的 `value` 是百分比，時間是秒，延遲是毫秒，成本是美元。

## 總表

| 編號 | 指標 | 類型 |
|---|---|---|
| MET-01 | 一句話 2 分鐘完成率 | 北極星 |
| MET-02 | 預約 2 分鐘完成率（以 session 計） | 北極星（產品層級對照版） |
| MET-03 | 首次提案接受率 | AI 品質訊號 |
| MET-04 | 提案修改率 | AI 品質訊號 |
| MET-05 | 追問後完成率 | AI 品質訊號 |
| MET-06 | 倒讚率 | AI 品質訊號 |
| MET-07 | 婉拒後改用表單完成率 | AI 品質訊號 |
| MET-08 | 每次成功任務成本 | 護欄 |
| MET-09 | p95 延遲 | 護欄 |
| MET-10 | 幽靈預約率 | 護欄（不得上升） |
| MET-11 | 訂錯房重訂率 | 護欄 |
| MET-12 | 預約漏斗轉換率 | 診斷 |
| MET-13 | 進頁到建立預約的時間中位數 | 診斷 |
| MET-14 | 手機 session 占比 | 診斷 |
| MET-15 | 手機轉換率 | 診斷 |
| MET-16 | 跨時區會議占比 | 診斷 |

## MET-01 一句話 2 分鐘完成率

| 欄位 | 內容 |
|---|---|
| 類型 | 北極星 |
| 定義 | 使用者送出一句話之後，2 分鐘內就把會議室訂好的比例。這是功能存在的理由：把「翻表單找空房」變成「講一句話就訂好」。 |
| 分子 | 分母中，送出後 120 秒內出現同一個 `request_id`、`created_via = nl` 的 `booking_created` 的請求數 |
| 分母 | 送出的一句話請求數（`nl_request_submitted`，以 `request_id` 計） |
| 來源事件 | EVT-01 nl_request_submitted、EVT-11 booking_created、EVT-12 booking_cancelled（品質調整版 `value_kept` 用） |
| 計算週期 | 每週（週一到週日，台北時間）；試點結束時另算整段 |
| 基準值 | 上線後才有（表單流程沒有「送出一句話」這個起點；兩組都算得出的對照版是 MET-02） |
| 目標值格式 | `≥ __._%`（百分比一位小數；treatment 組、試點整段；請求數 n ≥ ___ 才判）；門檻在 Ch 27 試點計畫定 |
| 可能被灌水的方式 | 提案卡預設自動確認：變快了，但訂錯的也算進分子（要和 MET-11 一起看）；只在簡單的請求才顯示輸入框，分母只剩容易的；把婉拒的請求從分母拿掉。SQL 附欄 `value_kept` 扣掉建立後 10 分鐘內就被取消的預約，它和 `value` 的差距變大就是警訊 |
| SQL | `sql/met01_nl_2min_completion.sql` |

## MET-02 預約 2 分鐘完成率（以 session 計）

| 欄位 | 內容 |
|---|---|
| 類型 | 北極星（產品層級對照版） |
| 定義 | 進入預約頁的 session 中，2 分鐘內就訂好的比例，不分走表單還是一句話。control 組沒有一句話，兩組比較要用這一個，不能用 MET-01。 |
| 分子 | 分母中，第一次進頁後 120 秒內有 `booking_created` 的 session 數 |
| 分母 | 有 `booking_page_viewed` 的 session 數 |
| 來源事件 | EVT-08 booking_page_viewed、EVT-11 booking_created |
| 計算週期 | 每週；基準值用整個基準期 |
| 基準值 | 13.9%（1,332／9,599 個 session；2026-09-01～11-30，全部租戶，只有表單） |
| 目標值格式 | `差中差 ≥ +__._ 個百分點`（treatment 相對 control，見 `sql/pilot_did.sql`；兩組各 n ≥ ___ 個 session） |
| 可能被灌水的方式 | 分母只算「看起來想訂」的 session（例如排除沒用篩選的），比例就上升；改 session 的切法（閒置 30 分鐘改成 5 分鐘），慢的 session 被切成兩段，後半段看起來很快 |
| SQL | `sql/met02_session_2min_completion.sql` |

## MET-03 首次提案接受率

| 欄位 | 內容 |
|---|---|
| 類型 | AI 品質訊號 |
| 定義 | 模型第一次回應就給出提案時，使用者一個欄位都沒改、直接確認的比例。它最直接反映「模型有沒有聽懂第一句話」。 |
| 分子 | 分母中，同一個請求在 turn 1 有 `nl_proposal_confirmed` 且 `edited = false` 的請求數 |
| 分母 | turn 1 的 `nl_response_shown` 是 `action = propose` 的請求數 |
| 來源事件 | EVT-02 nl_response_shown、EVT-03 nl_proposal_confirmed |
| 計算週期 | 每週；依 `prompt_version` 分開算 |
| 基準值 | 上線後才有 |
| 目標值格式 | `≥ __._%`（每週；同一個 `prompt_version`；分母 n ≥ ___） |
| 可能被灌水的方式 | 讓模型沒把握就一律追問，分母只剩有把握的提案；把「確認」按鈕做得很大、修改入口藏起來，接受率上升但訂錯的人變多（看 MET-11） |
| SQL | `sql/met03_first_proposal_acceptance.sql` |

## MET-04 提案修改率

| 欄位 | 內容 |
|---|---|
| 類型 | AI 品質訊號 |
| 定義 | 被確認的提案中，使用者確認前自己動手改過欄位的比例。改得多，代表提案常常差一點；改的是哪個欄位見 `sql/pilot_nl_breakdown.sql`。 |
| 分子 | 分母中，確認前同一個 `request_id`、同一個 `turn` 至少有一筆 `nl_proposal_edited` 的提案數 |
| 分母 | `nl_proposal_confirmed` 的筆數 |
| 來源事件 | EVT-03 nl_proposal_confirmed、EVT-04 nl_proposal_edited |
| 計算週期 | 每週；依 `prompt_version` 分開算 |
| 基準值 | 上線後才有 |
| 目標值格式 | `≤ __._%`（每週；分母 n ≥ ___） |
| 可能被灌水的方式 | 把修改入口藏起來，使用者只好取消重訂，修改率下降但錯誤沒少（看 MET-11）。SQL 附欄 `numerator_by_flag` 用確認事件自己的 `edited` 屬性算同一件事，兩欄不一致代表埋點有問題，這個數字就不能信 |
| SQL | `sql/met04_proposal_edit_rate.sql` |

## MET-05 追問後完成率

| 欄位 | 內容 |
|---|---|
| 類型 | AI 品質訊號 |
| 定義 | 模型追問過的請求，最後用一句話訂成的比例。追問是為了把事情做成；問了卻沒訂成，代表問題問錯或問太多。 |
| 分子 | 分母中，同一個 `request_id` 有 `created_via = nl` 的 `booking_created` 的請求數 |
| 分母 | 至少一輪 `nl_response_shown` 是 `action = clarify` 的請求數 |
| 來源事件 | EVT-02 nl_response_shown、EVT-05 nl_clarify_answered、EVT-11 booking_created |
| 計算週期 | 每週 |
| 基準值 | 上線後才有 |
| 目標值格式 | `≥ __._%`（每週；分母 n ≥ ___）；SQL 附欄 `answered`（有回答追問的請求數）一起報 |
| 可能被灌水的方式 | 只在使用者一定答得出來時才追問（分母變小、比例變高），其他時候直接猜；追問後不管使用者答什麼都硬給提案 |
| SQL | `sql/met05_post_clarify_completion.sql` |

## MET-06 倒讚率

| 欄位 | 內容 |
|---|---|
| 類型 | AI 品質訊號 |
| 定義 | 顯示給使用者的回應中，被按倒讚的比例。會按讚或倒讚的人本來就少，它是警報器，不是滿意度。 |
| 分子 | `rating = down` 的 `nl_feedback` 筆數 |
| 分母 | `nl_response_shown` 的筆數（每一輪回應一筆） |
| 來源事件 | EVT-02 nl_response_shown、EVT-07 nl_feedback |
| 計算週期 | 每週（每天的量太少，兩三個倒讚就讓比例跳很大） |
| 基準值 | 上線後才有 |
| 目標值格式 | `≤ _._%`（每週；回應數 n ≥ ___）；引用時寫明分母是「顯示的回應」 |
| 可能被灌水的方式 | 把讚／倒讚按鈕藏起來或多一層才按得到，回饋變少，倒讚率看起來變低；把分母換成「有評分的回應」（SQL 附欄 `down_among_rated`），數字差好幾倍，兩種分母不能混著比 |
| SQL | `sql/met06_thumbs_down_rate.sql` |

## MET-07 婉拒後改用表單完成率

| 欄位 | 內容 |
|---|---|
| 類型 | AI 品質訊號 |
| 定義 | 看到婉拒的請求中，使用者在同一個 session 改用表單訂成的比例。好的婉拒要說明能怎麼做（行為規則 B7），讓使用者走得下去。 |
| 分子 | 分母中，同一個 session 在婉拒之後有 `created_via = form` 的 `booking_created` 的請求數 |
| 分母 | 有 `nl_declined_shown` 的請求數 |
| 來源事件 | EVT-06 nl_declined_shown、EVT-11 booking_created |
| 計算週期 | 每月（婉拒的量少，週資料太稀） |
| 基準值 | 上線後才有 |
| 目標值格式 | `≥ __._%`（每月；分母 n ≥ ___）；一定要和婉拒率（EVT-02 中 `action = decline` 的占比）一起報 |
| 可能被灌水的方式 | 婉拒後自動跳到表單並帶入內容，比例上升，但本來該由模型完成的請求也被推去表單（婉拒率跟著上升） |
| SQL | `sql/met07_decline_fallback_completion.sql` |

## MET-08 每次成功任務成本

| 欄位 | 內容 |
|---|---|
| 類型 | 護欄 |
| 定義 | 一句話功能花掉的模型費用，除以用一句話訂成的請求數。失敗、放棄與追問的每一輪都算在分子裡，因為那些錢一樣花掉了。不含人工覆核（Ch 9 的公式有，正式上線後的單次請求沒有）。 |
| 分子 | 期間內所有 `nl_response_shown` 的 `cost_usd` 加總 |
| 分母 | 有 `created_via = nl` 的 `booking_created` 的不重複 `request_id` 數 |
| 來源事件 | EVT-02 nl_response_shown、EVT-11 booking_created |
| 計算週期 | 每週；試點整段另算 |
| 基準值 | 上線後才有 |
| 目標值格式 | `≤ $_.______`（美元；整段；上限取 Ch 9 算出的每次成功任務成本）；`cost_usd` 是依官方價目換算的等值金額，引用時寫「以 2026-11 官方價目為準」 |
| 可能被灌水的方式 | 只算成功請求的成本（分子漏掉失敗花的錢）；把後來被取消重訂的預約也算成功（分母偏大）；換更便宜的模型讓成本下降、成功率也下降，要和 MET-01、MET-03 一起看 |
| SQL | `sql/met08_cost_per_success.sql` |

## MET-09 p95 延遲

| 欄位 | 內容 |
|---|---|
| 類型 | 護欄 |
| 定義 | 從使用者送出（或回答追問）到回應顯示在畫面上，95% 的回應在多少毫秒內完成。 |
| 分子 | 不適用（分布統計）：`nl_response_shown` 的 `latency_ms` 由小到大排序，取第 ceil(0.95 × n) 筆 |
| 分母 | 不適用（分布統計）：n＝期間內 `nl_response_shown` 的筆數 |
| 來源事件 | EVT-02 nl_response_shown |
| 計算週期 | 每天（觀測，`sql/monitor_daily.sql`）與每週（門檻）；SQL 附 p50 |
| 基準值 | 上線後才有 |
| 目標值格式 | `≤ ____ ms`（毫秒；一天的回應數少於 __ 筆不判） |
| 可能被灌水的方式 | 逾時、沒顯示出來的回應沒有這個事件，p95 看不到最慢的那群（要另外看後端的逾時數）；只量伺服器處理時間、不量到畫面顯示 |
| SQL | `sql/met09_p95_latency.sql` |

## MET-10 幽靈預約率

| 欄位 | 內容 |
|---|---|
| 類型 | 護欄（不得上升） |
| 定義 | 訂了沒來、也沒取消的預約，占沒取消的預約的比例。幽靈預約讓會議室在畫面上看起來被佔走，別人訂不到；一句話讓訂房變容易，可能讓隨手亂訂變多，所以列為護欄。 |
| 分子 | 分母中，沒有 `checkin_recorded` 的預約數（應等於 `no_show_released` 的筆數） |
| 分母 | 期間內建立、而且沒有 `booking_cancelled` 的預約數 |
| 來源事件 | EVT-11 booking_created、EVT-12 booking_cancelled、EVT-13 checkin_recorded、EVT-14 no_show_released |
| 計算週期 | 每週（以預約建立的時間歸週）；基準值用整個基準期 |
| 基準值 | 16.9%（943／5,584 筆沒取消的預約；2026-09-01～11-30，全部租戶） |
| 目標值格式 | `差中差 ≤ +_._ 個百分點`（treatment 相對 control，見 `sql/pilot_did.sql`；兩組各 n ≥ ___ 筆沒取消的預約；信賴區間跨過門檻時判「不確定」，不判通過） |
| 可能被灌水的方式 | 讓報到更容易（App 一鍵報到、不必到場），幽靈率下降但人還是沒來；放寬取消時限（開始後還能取消），幽靈變成取消；只拿 treatment 自己的前後比，會把季節變化算到功能頭上 |
| SQL | `sql/met10_ghost_rate.sql` |

## MET-11 訂錯房重訂率

| 欄位 | 內容 |
|---|---|
| 類型 | 護欄 |
| 定義 | 同一位使用者取消一筆預約後 10 分鐘內，又建立一筆同一天的預約（換房或換時段）；這種被取消的預約占所有預約的比例。它是「訂錯了」最直接的行為痕跡。 |
| 分子 | 分母中，被取消、而且取消後 10 分鐘內同一位使用者建立了開始日期相同的另一筆預約的預約數 |
| 分母 | 期間內建立的預約數（`booking_created`） |
| 來源事件 | EVT-11 booking_created、EVT-12 booking_cancelled |
| 計算週期 | 每週；基準值用整個基準期 |
| 基準值 | 5.07%（319／6,293 筆預約；2026-09-01～11-30，全部租戶；嚴格版 `value_strict` 為 4.35%） |
| 目標值格式 | `≤ _.__%`（兩位小數；整段；n ≥ ___ 筆預約）；試點時看差中差 |
| 可能被灌水的方式 | 讓使用者直接「修改」預約而不是取消重訂，重訂率下降但錯誤沒少（要另外量修改）。這個定義也會收到「提前訂好、後來改期」的正常行為；SQL 附欄 `value_strict`（建立後 30 分鐘內就取消才算）把它排除，兩者的差距就是被誤收的改期 |
| SQL | `sql/met11_rebook_rate.sql` |

## MET-12 預約漏斗轉換率

| 欄位 | 內容 |
|---|---|
| 類型 | 診斷 |
| 定義 | 進入預約頁的 session 中，最後建立了預約的比例。北極星變了，先來這裡看是哪一步變了（逐步漏斗見 `sql/funnel.sql`）。 |
| 分子 | 分母中，有 `booking_created` 的 session 數（一個 session 重訂兩次也只算一次） |
| 分母 | 有 `booking_page_viewed` 的 session 數 |
| 來源事件 | EVT-08 booking_page_viewed、EVT-09 room_filter_used、EVT-10 booking_form_submitted、EVT-11 booking_created |
| 計算週期 | 每週；基準值用整個基準期 |
| 基準值 | 62.7%（6,019／9,599 個 session；2026-09-01～11-30，全部租戶） |
| 目標值格式 | `≥ __._%`（每週；n ≥ ___ 個 session） |
| 可能被灌水的方式 | 拿掉不常轉換的入口（例如提醒推播帶進來的瀏覽），分母變小、比例變高；用事件列數代替 session 數，重送與重複事件會讓中間步驟虛胖（見 `sql/funnel.sql` 的 `raw_event_rows`） |
| SQL | `sql/met12_booking_conversion.sql` |

## MET-13 進頁到建立預約的時間中位數

| 欄位 | 內容 |
|---|---|
| 類型 | 診斷 |
| 定義 | 訂成的 session 從第一次進入預約頁到第一筆預約建立，花了幾秒；取中位數。 |
| 分子 | 不適用（分布統計）：每個 session 的秒數由小到大排序，取中間那筆（偶數筆取中間兩筆平均） |
| 分母 | 不適用（分布統計）：n＝同時有 `booking_page_viewed` 與 `booking_created` 的 session 數 |
| 來源事件 | EVT-08 booking_page_viewed、EVT-11 booking_created |
| 計算週期 | 每週；基準值用整個基準期 |
| 基準值 | 163 秒（中位數；n = 6,019 個訂成的 session；2026-09-01～11-30，全部租戶） |
| 目標值格式 | `≤ ___ 秒`（中位數；n ≥ ___ 個訂成的 session） |
| 可能被灌水的方式 | 只看訂成的 session（存活者偏差），放棄的人花掉的時間都不見了，要和 MET-12 一起看；預先幫使用者填好欄位，時間變短但訂錯變多 |
| SQL | `sql/met13_median_time_to_book.sql` |

## MET-14 手機 session 占比

| 欄位 | 內容 |
|---|---|
| 類型 | 診斷 |
| 定義 | 進入預約頁的 session 中，用手機的比例。它決定手機體驗有多重要，也是排序時 Reach 的依據之一。 |
| 分子 | 分母中，進頁時 `device = mobile` 的 session 數 |
| 分母 | 有 `booking_page_viewed` 的 session 數 |
| 來源事件 | EVT-08 booking_page_viewed |
| 計算週期 | 每月 |
| 基準值 | 30.0%（2,882／9,599 個 session；2026-09-01～11-30，全部租戶） |
| 目標值格式 | 不設目標（描述性指標）；報告時寫成 `__._%（n = ___）` |
| 可能被灌水的方式 | 用事件列數算，手機 App 5.4.0 重複送出的 `room_filter_used` 會讓手機看起來更多；「用過手機的使用者占比」是另一個指標（`sql/reach_segments.sql`），兩者不能互換 |
| SQL | `sql/met14_mobile_share.sql` |

## MET-15 手機轉換率

| 欄位 | 內容 |
|---|---|
| 類型 | 診斷 |
| 定義 | 用手機進入預約頁的 session 中，最後建立了預約的比例；和桌機並排看，差距就是手機表單的代價。 |
| 分子 | 分母中，有 `booking_created` 的 session 數 |
| 分母 | 進頁時 `device = mobile` 的 session 數 |
| 來源事件 | EVT-08 booking_page_viewed、EVT-11 booking_created |
| 計算週期 | 每週；基準值用整個基準期 |
| 基準值 | 51.4%（1,480／2,882 個手機 session；同期桌機 67.6%；2026-09-01～11-30，全部租戶） |
| 目標值格式 | `≥ __._%`，或寫成和桌機的差距 `≤ __._ 個百分點`（n ≥ ___） |
| 可能被灌水的方式 | 把「用手機開、回到電腦訂」的人算成手機流失；只算 App 不算手機瀏覽器，母體就變了 |
| SQL | `sql/met15_mobile_conversion.sql` |

## MET-16 跨時區會議占比

| 欄位 | 內容 |
|---|---|
| 類型 | 診斷 |
| 定義 | 建立的預約中，與會者有人在其他時區的比例。跨時區會議要換算時間、多半要視訊設備，是行為規則 B1、B2、B3 最常被考驗的地方。 |
| 分子 | 分母中，`has_remote_tz = true` 的預約數 |
| 分母 | 期間內建立的預約數（`booking_created`） |
| 來源事件 | EVT-11 booking_created |
| 計算週期 | 每月 |
| 基準值 | 22.7%（1,431／6,293 筆預約；2026-09-01～11-30，全部租戶） |
| 目標值格式 | 不設目標（描述性指標）；報告時寫成 `__._%（n = ___）` |
| 可能被灌水的方式 | `has_remote_tz` 由邀請名單的時區推得，外部來賓沒有時區資料就被當成同時區，占比被低估；各租戶的海外據點數差很多，跨租戶平均會掩蓋差異 |
| SQL | `sql/met16_cross_tz_share.sql` |

## 試點期的數字

跑 `sql/met*.sql` 會同時看到 `period = pilot` 的列。那是**模擬的** 2027-01 試點資料，用來示範 Ch 27 的試點分析與 Ch 33 的觀測查詢，不是實際發生的結果：不能當基準值，也不能拿去宣稱功能成效。兩組怎麼比，用 `sql/pilot_did.sql`（差中差）而不是只看 treatment 自己的前後差。
