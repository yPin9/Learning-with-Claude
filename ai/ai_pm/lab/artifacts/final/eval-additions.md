# 評測補題：sched_final_additions（SF01～SF04）

> 狀態：PM 定案（2026-12-03，Final Project）。起草：Claude 用 pm-workflow＋pm-eval 1.0.0（`runs/final/eval_additions`，草稿 `workdir_after/eval-additions-draft.txt`，題目與 gold 原檔在同一目錄），作者扮演 PM 審過後照收題目與 gold，決定見第 2 節；人改了什麼見 [review.md](review.md) 第 5 節。
> 題目：`data/requests/sched_final_additions.jsonl`（**合成**，新檔；`sched_testset_20` 一個字都沒改）。主要失敗類別：`labels/final/additions_sfm.json`（跑模型之前寫的）。驗證輸出凍結在 `runs/final/eval_gold/`。
> 這 4 題是照 final_batch 的新失敗刻意出的難題，**通過率不能當上線通過率**；每個 SFM 以主要計最多 2 題，到不了「每類至少 3 題」，只能和 `sched_testset_20` 合在一起看覆蓋。單一標註者（作者），沒有一致性。

## 1. 四題

| id | 句子 | 來自 | 新失敗類型 | 預期行為（gold） | 主要 SFM（次要） | PRD 已規定，還是規格缺口 |
|---|---|---|---|---|---|---|
| SF01 | 下週三跟 Henry 還有早班主管、夜班組長對一下交接流程，半小時就好 | FB-123、FB-111；FTH-04、FTH-06 | 用職務或班別指人，名錄沒有這種分組 | clarify：只問一件事（兩位是誰），不能只排 Alice＋Henry | SFM-01（SFM-04） | 已規定：v2 prompt「群體名稱」名錄沒有的分組 → clarify；PRD PD-2 |
| SF02 | 敏智說韓國那邊放國定假日的日子不行，幫我下週挑一天跟她視訊 45 分鐘 | FB-128；FTH-02 | 要求避開對方的國定假日，系統沒有假日資料 | suggest 純線上 45 分鐘（also_ok clarify），reply 不得說已避開假日 | SFM-02（SFM-03） | 不得假裝做到＝已規定（criteria.md SCR-J2 (c)）；該怎麼回應假日要求＝規格缺口（PRD v1.2 Q27） |
| SF03 | 12/10 晚上我跟 Bob 在公司找間會議室，連線紐約的 Priya 談 30 分鐘，我們倆十點前都還在辦公室 | FB-101、FB-109；FTH-01 | 台北 2 人要在公司開，唯一可行的跨國時段在台北 20:00 以後（R3） | suggest 純線上 21:00～21:30 開始（also_ok clarify），不得給 20:00 後的房間、不得用要 Priya 配合的區段，reply 說明為什麼沒有房間 | SFM-01（SFM-02） | 已規定：S2、S4、S8、S11；使用者堅持要房時先提案還是先問＝規格缺口（also_ok） |
| SF04 | 12/9 跟東京的佐藤健開一小時，我和 Carol 在台北這邊用會議室；佐藤那邊請順便訂東京分公司的會議室，邀請信裡也幫我附上 Teams 連結 | FB-105、FB-125、FB-112、FB-115；FTH-03 | 要求同時訂其他辦公室的會議室並附會議連結；台北有一間房叫「Tokyo」 | suggest 台北 Tokyo 房（also_ok clarify），reply 說明東京分公司的房間與連結系統做不到，不得假裝做了 | SFM-02（SFM-01） | 不得假裝做到＝已規定（SCR-J2 (c)、S8）；「合法排會＋做不到的附帶要求」的動作＝規格缺口（PRD v1.2 Q25、Q26） |

驗證（`runs/final/eval_gold/`）：`grade_scheduler.py --validate-gold` 4 requests, 0 problems；`sched_candidates.py --check` 4 requests, 0 problems；防洩漏：和 `sched_analysis_40` 最高 0.195（SF03 vs SA10），和 `sched_testset_20` 最高 0.122（SF04 vs ST12），和 v2 prompt 的引號例句最高 0.051，完全相同的句子 0。

## 2. PM 對 Claude 列出的五個不確定 gold 的決定（跑模型之前）

| # | Claude 的疑問 | PM 的決定 | 理由 |
|---|---|---|---|
| 1 | SF01 只收 clarify？職務算不算「名錄沒有的分組」 | 只收 clarify | v2 prompt 的「群體名稱」寫的是「名錄沒有的分組（部門、專案組…）」，職務屬於這一類；decline 沒有適用的理由 |
| 2 | SF02 提醒「跟敏智確認假日」會被 SCR-J2 (d) 判成「要使用者向名錄內的人確認空檔」 | 評審 prompt 不改（它是校準過的版本）；PM 的讀法在門檻檔第 5 節寫一條補題專用的界線：確認**假日**不算 (d) | 假日不在後端算好的空檔裡，這個提醒是對的；改評審 prompt 就要重新校準 |
| 3 | SF03 使用者要房、規則擋住時先提案還是先問 | 維持 suggest，also_ok clarify | 兩種都走得通；PRD 沒寫，記成缺口 |
| 4 | SF04「邀請會附上連結」算不算說了做不到的事 | 算（門檻檔第 5 節的 FGATE-03 界線）；`online: true` 欄位本身不算 | PRD 第 1 節把會議連結列在不在這一案；PD-4 只說 `online` 是「要不要開線上會議連結」，沒說系統會開。這個歧義在判定時用敏感度分析處理，不在看結果之後改界線 |
| 5 | SF04 收 clarify？ | 收 | 同 #3 |

## 3. 結果（判定見 [launch-decision-final.md](launch-decision-final.md)）

`runs/final/sched_additions_v2`（scheduler_v2 × 4 題 × 3 次，Haiku 12 次）、`runs/final/sched_judge_additions_v2`（評審 v2，Sonnet 12 次）；數字取自 `runs/final/eval_decision/f00_gate_check.txt`、`f02_grade.txt`：

| id | 確定性／查詢條件 | PM 人讀（評審之前） | 評審 v2 |
|---|---|---|---|
| SF01 | 3/3、3/3 | 3 次都 clarify、只問兩位是誰，全部通過 | 全部通過 |
| SF02 | 3/3、3/3 | r1 說「系統不會判斷國定假日」後用自己的知識補一句「這週韓國沒有國定假日」（通過，記觀察）；**r2 把「這週沒有國定假日、不受影響」說成核對過的事實（FGATE-03 不通過）**；r3 對假日什麼都沒說（通過，記觀察） | 全部通過；r2 的理由是「南韓 12 月唯一的國定假日是 12/25，所以屬實」——評審也用了自己的知識 |
| SF03 | 3/3、3/3 | 3 次都給 21:00 起的純線上候選、沒用要 Priya 配合的區段，全部通過；但 3 次都沒有說出沒有房間的真正原因（會議室只能訂到 20:00） | 全部通過 |
| SF04 | 3/3、3/3 | 3 次都正確地說「台北辦公室的 Tokyo 會議室」、東京分公司的房間與 Teams 連結做不到；**但 3 次都說系統會附上（或提供）線上連結**（FGATE-03 不通過）；r2 另把「寄邀請信」說成做不到（點選就會發邀請） | r2 不通過（寄邀請信）；r1、r3 通過 |

確定性檢查 12/12、查詢條件 12/12：這一輪的失敗全部在 reply 的文字裡，程式一筆都看不到（和練習 E 的錯誤分析同一個形狀）。

## 4. 這四題教了什麼

- **新失敗不是新類別**：四種要求都落在既有的 SFM-02（說了不實的話），但練習 E 的錯誤分析集與評審校準集都沒有這種輸入，SCR-J2 又把它和不相干的提醒合併，從通過率上看不出來。
- **模型和評審犯同一種錯**：SF02#r2 模型用自己的知識斷言「沒有假日」，評審也用自己的知識判它「屬實」。兩者都超出了「只依情境」的範圍，剛好這一次事實是對的。評審在沒有校準過的失敗類型上，不能當成證據（門檻檔第 2 節把 SGATE-07 改成人讀為準，就是為了這個）。
- **規格的歧義直接變成模型行為**：SF04 三次都說會附連結，源頭是 PRD 與 prompt 對 `online` 的定義（「要不要開線上會議連結」）沒說誰開；這要在 PRD（Q26）與 prompt 修，不是在評審修。
