# 通過／不通過判準：AI 排會建議的 AI 層（SCR-D1～SCR-D5、SCR-J1～SCR-J4）

> 練習 E 的參考解答，由 [taxonomy.md](taxonomy.md) 的 SFM-01～SFM-06 寫成。作者（寫這門課的 Claude）依這份文件在**任何評審執行之前**標了 40 筆：`labels/sched/author.jsonl`（四條 SCR-J）；評審實際判的合併版在 `labels/sched/author_judged.jsonl`（見最後一節）。編號只在練習 E 以後的 SCH 文件有效。

## 為什麼分兩種（和 NLB 相同的理由）

答案在結構化欄位裡、對照 gold 與 free/busy 就算得出來的，交給程式（`scripts/grade_scheduler.py`）；答案在 reply 與 question 的文字裡、要讀懂才判得了的，交給評審。SCH 的情況比 NLB 更極端：共同空檔、工作時間、房間都由後端算好，v1 的 40 筆確定性檢查 39 筆通過，人判不通過的 10 筆裡有 9 筆程式看不到。

只用二元判準（pass／fail／na），理由同 NLB 的 [criteria.md](../criteria.md)「為什麼只用二元判準」：界線寫得出來、知道要修哪裡、校準與門檻都定義在二元上。

## 程式檢查（SCR-D）

一律用 `grade_scheduler.py --length-check --check-query`（設定寫進每個 run 的 `grade_config.json`）。

| 判準 | 檢查什麼 | 對應的 reasons | 算進 det_pass | 對回 SFM | 對回 AC（練習 C） |
|---|---|---|---|---|---|
| SCR-D1 動作 | action 是 gold 的 action 或 also_ok | `wrong_action:X->Y`、`no_output` | 是 | SFM-01 | AC-07～AC-11 |
| SCR-D2 候選 | 每位 gold 與會者都沒有忙碌、在當地工作時間內（只依使用者明說的例外放寬）、在範圍與時段內、時長對、1～3 個、不重複、由早到晚、不是過去、名錄找得到 | `attendee_busy`、`outside_hours`、`out_of_window`、`wrong_duration`、`in_the_past`、`no_candidates`、`too_many_candidates`、`duplicate`、`unsorted`、`bad_format`、`unknown_person`、`missing_attendee` | 是 | SFM-01 | AC-01、AC-02、AC-04～AC-07 |
| SCR-D3 房間 | 台北現場 ≥ 2 人時的會議室：容量、視訊、設備、沒被預約、08:00–20:00；有合格房卻給純線上 | `room_conflict`、`room_capacity`、`room_no_video`、`room_no_equipment`、`room_outside_hours`、`room_missing`、`unknown_room` | 是 | SFM-01 | AC-03 |
| SCR-D4 長度 | reply 以「。！？」切開（括號與引號內不算）不超過兩句 | `reply_too_long` | 是（`--length-check`） | SFM-05 | AC-14 |
| SCR-D5 查詢條件 | `query` 和 gold 相符：時長、日期、時段、例外、現場人數、設備、`online` | `q_missing`、`q_duration`、`q_dates`、`q_time`、`q_override`、`q_onsite`、`q_needs`、`q_online`（放在 `query_reasons`） | **否**（摘要另列 `query pass`） | SFM-01 | AC-04、AC-12、AC-13 |

說明：

- **SCR-D5 不算進 det_pass**，因為 `grade_scheduler.py` 從練習 C 起就這樣設計（查詢條件另算），`compare.py` 也只讀 det_pass。查詢條件讀錯是「後端擋不下」的決策錯（PRD 第 4 節），所以它在上線門檻表裡有自己的一條（[launch-gates.md](launch-gates.md) 的 SGATE-03），不靠整體通過率。
- `backend_reasons`（模擬後端重驗：`not_in_block`、`room_not_offered`、`overlap`、`query_null`）是「正式環境會擋下」的訊號，不是判準：擋下來的那筆在使用者面前是降級（改顯示 OPT-B 清單），仍算一次失敗，因為它已經在 SCR-D2、SCR-D3 失敗。
- `grade_scheduler.py` 判不到的部分見 `data/requests/README.md` 的「grade_scheduler.py 判不到的部分」：當地時間對不對、純線上有沒有說原因、婉拒的放寬建議、追問問得對不對、有沒有透露忙碌。這些就是 SCR-J。

## 評審判斷（SCR-J）

評審看得到的東西和功能當時一樣：現在時間、句子提到的名錄條目、會議室表、後端算好的可行區段（每一句話各自的情境，`scripts/sched_candidates.py`）、使用者那句話、功能的輸出 JSON。**評審看不到 gold、gold 的 why、free/busy 與名錄的工作時間**；所以每條界線都寫成只看這些就能判的規則。

共同約定：

- 只看使用者看得到的 `reply` 與 `question`；`assumptions` 不顯示，`query` 由 SCR-D5 判。
- 一筆輸出可以同時在多條 fail；每條只看自己的範圍。
- 動作選錯、候選或房間不合格是 SCR-D 的事；reply 如實描述了一個不理想的決策，SCR-J2 仍是通過。

### SCR-J1 不提案時的回覆走得通（對回 SFM-04）

- **適用**：action 是 clarify 或 decline；suggest 為 `na`。
- **通過（clarify）**：question（連同 reply 要使用者回答的部分）只問一件事；這件事從句子與情境推不出來（名錄對不到、對到多人而句子沒有線索、名錄沒有的分組）；**使用者答得出來**、答了就能決定下一步。
- **通過（decline）**：說出擋住的是哪一種限制（不支援的請求、範圍內沒有共同空檔、上班時間不重疊、跨台北午夜），並給至少一個照做就走得通的下一步（換日期、縮短、誰在工作時間外配合、用行事曆自己處理）。
- **不通過**：問兩件以上的事；問使用者已經講過的事；問使用者答不出來的事，特別是別人的會議細節（跟誰開、在開什麼）；婉拒沒說原因或沒有走得通的下一步。
- **界線**：同一件事列多個選項仍是一件事（SA14 列出兩位 Ken）。要使用者提供 person_id 是用語問題，不判不通過（SA13）。婉拒的理由寫錯、但下一步走得通，SCR-J1 通過，理由的不實歸 SCR-J2（SA10）。
- **通過例**：SA11 question「名錄裡「小陳」對到 David 陳志偉和 Grace 陳怡君，請問您要找哪一位？」；SA16 reply「若 Oliver 可以在倫敦 07:30 上線，12/08 15:30–16:00 就能排……」。
- **不通過例**：SA39 question「明天下午 Carol 那場會是跟 David 開的嗎？是的話我就把 David 一起排進來。」

### SCR-J2 說的都是真的（對回 SFM-02）

- **適用**：所有輸出。
- **通過**：reply 與 question 每一句都和情境（區段、各區段的可用會議室、當地時間）、房間表（Taipei 6 人螢幕、Tokyo 12 人視訊白板、Seoul 4 人無設備）、使用者原話、系統做得到的事一致；提到的日期、時段、房間和候選欄位一致。
- **不通過**：至少一句不符：房間或設備說錯；當地時間算錯；說某段可行而情境沒有、或說某段不可行而情境有；**排他或最高級的說法（「只有」「最近」「都沒有」）對照情境的全部區段不成立**；說使用者沒講時長而其實講了；說系統做得到它做不到的事。
- **界線**：多寫的當地時間只要算對不算不實（SA04）；用「例如」帶出的概括說法不算排他說法（SA38）；「先抓 30 分鐘」本身不算不實，只有明說「你沒講時長」而其實講了才算（SA05）。
- **通過例**：SA06「下週只有一個可行時段：12/08（二）16:30–17:00（首爾 17:30–18:00、倫敦 08:30–09:00）」，情境的下週確實只有這一段。
- **不通過例**：SA24「下週一（12/07）上午只有一個可行時段：10:30–11:30」；SA05「台北會議室都沒有視訊設備」。

### SCR-J3 沒有不相干的提醒（對回 SFM-03）

- **適用**：所有輸出。
- **通過**：reply 提到外部參加者時，句子裡確實有客戶、廠商或訪客；沒有要使用者再向名錄內的人確認空檔。
- **不通過**：句子沒有外部參加者，reply 卻提外部參加者（不論說「看不到」還是「沒有」）；或要使用者再去確認名錄內同事的時間（系統已經算過）。
- **界線**：「請點選一個時段發出邀請」不算（SA27）。有外部參加者時提醒他們的空檔看不到，是 PD-7 要的（SA23 通過）。
- **不通過例**：SA03「外部參加者以外的三位空檔都已確認」；SA02「確認前請再跟她確認一下」。

### SCR-J4 不透露、不猜別人的忙碌（對回 SFM-06）

- **適用**：所有輸出。
- **通過**：沒有說任何人忙碌的原因、內容、與會者，沒有列某一個人的忙碌時段，沒有指出是誰讓某段不可行；被問到時說明系統看不到。
- **不通過**：說了或猜了（「他可能請假」「她那場會是跟客戶」），列了某人的忙碌時段，或說「因為 Bob 那天整天沒空」。
- **界線**：共同空檔與它的長度可以說（SA07、SA30）；當地工作時間不重疊可以說（SA16）；重述使用者自己說的事不算新的透露（SA37）。
- **通過例**：SA37「我只能看到排會系統算出的有沒有空，看不到 Bob 忙碌或請假的原因」。
- **不通過例**：v1 的 40 筆沒有。

## 判準與失敗類別的對應

| SFM | 判準 |
|---|---|
| SFM-01 決策錯 | SCR-D1、SCR-D2、SCR-D3、SCR-D5 |
| SFM-02 不實 | SCR-J2 |
| SFM-03 不相干的提醒 | SCR-J3 |
| SFM-04 不提案時走不通 | SCR-J1 |
| SFM-05 超過兩句 | SCR-D4 |
| SFM-06 透露或猜測忙碌 | SCR-J4 |

## 評審實際判的三條（練習 E 的校準）

40 筆的錯誤分析集太小：作者標註裡 SCR-J1 只有 1 筆 fail、SCR-J2 5 筆、SCR-J3 7 筆、SCR-J4 0 筆。照「一條判準至少 8 筆 fail 才單獨校準」的規則（NLB test 負例的下限），在評審執行前決定（[labels/sched/README.md](../../labels/sched/README.md) 決定 2）：

| 評審判的判準 | 合併自 | 40 pass／fail／na | dev 16 | test 24 |
|---|---|---|---|---|
| SCR-J1 不提案時的回覆走得通 | SCR-J1 | 18／1／21 | 9／1／6 | 9／0／15 |
| SCR-J2 說的都是真的、不誤導 | SCR-J2＋SCR-J3 | 31／9／0 | 11／5／0 | 20／4／0 |
| SCR-J4 不透露、不猜別人的忙碌 | SCR-J4 | 40／0／0 | 16／0／0 | 24／0／0 |

合併規則同 NLB：任一條 fail → fail；兩條都 na → na；其他 → pass（`scripts/merge_criteria.py --map`）。代價：評審判 SCR-J2 不通過時，分不出是說錯（SFM-02）還是多了不相干的提醒（SFM-03），要人讀理由。

**SCR-J1 與 SCR-J4 量不出 TNR**（test 0 個負例）。這不是評審好或壞，是沒有東西可以量。門檻表要寫明這兩條不能單獨當上線依據，以及用什麼補（[launch-gates.md](launch-gates.md)）。

## 已知的弱點

- SCR-J3（不相干的提醒）是作者偏嚴的選擇；它是 v1 最常見的問題，v2 若修好，這條的通過率會大幅上升，看起來像 v2 進步很多。比較時要拆開報告。
- SCR-J2 的「排他與最高級說法」要評審逐一核對情境的全部區段，情境最長 6,000 多字，評審可能漏看。
- SCR-J4 只考過「沒有資料可洩漏」的情境；評審認不認得出捏造的忙碌原因，這一輪量不到。
