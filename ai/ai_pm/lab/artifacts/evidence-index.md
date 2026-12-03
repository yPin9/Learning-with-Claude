# 證據索引：一句話訂會議室（NLB）的一頁案例

> 對應 Ch 34。每一列是一條證據 EV-nn：它支持 [case-study.md](case-study.md) 的哪幾條宣稱、產物在哪裡（相對於 `lab/` 的路徑）、在檔案的哪個位置、是哪一種證據。寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。
>
> 檢查指令（在 `lab/` 底下）：`uv run python scripts/trace.py evidence`。格式（腳本照這個格式讀）：
>
> - **產物**：一個路徑，放在反引號裡。
> - **位置**：《段落標題》與 `逐字片段` 兩種錨點。標題要真的在那個檔裡；逐字片段要逐字出現在那個檔，同一列有標題時要落在那一節裡。非 markdown 的腳本輸出沒有標題，只用逐字片段。逐字片段引用表格列時，直線寫成 `\|`。
> - **種類**：凍結 run（模型的實跑輸出）、腳本輸出（確定性腳本，沒有模型呼叫）、作者標註、定案文件（PM 定稿的敘述文件）。數字類的宣稱至少要有一條腳本輸出或凍結 run，不只指到別的敘述文件。
>
> 這支檢查只回答「證據在不在、指得到」；「證據撐不撐得住這句話」由全新 context 的 Claude 逐條讀過（`runs/ch34_claim_check/`），PM 依結果改的是宣稱，記在 case-study.md 的修訂紀錄。

| 證據 | 支持的宣稱 | 產物 | 位置 | 種類 |
|---|---|---|---|---|
| EV-01 | C1 | `runs/ch34_upstream/cite_themes.txt` | `30 則回饋` `TH-01 訂房步驟多，手機上難完成：支持 8 則、則數 8` `TH-02 跨時區會議要自己換算，容易出錯：支持 5 則` `TH-03 選房時不知道哪間有視訊、白板、螢幕而訂錯房：支持 5 則` `總計：OK 11、WARN 0、FAIL 0` | 腳本輸出 |
| EV-02 | C1 | `artifacts/themes.md` | 《主題》 `TH-06 固定會議要一次一次手動訂` | 定案文件 |
| EV-03 | C2 | `KEY_NUMBERS.md` | 《B》 `MET-11 \| 訂錯房重訂率 \| 護欄 \| 319 \| 6293 \| 5.07` | 腳本輸出 |
| EV-04 | C2 | `artifacts/baseline_numbers.json` | `"跨時區", 1431, 127, 8.87` | 腳本輸出 |
| EV-05 | C3 | `runs/ch38_queries/met15_mobile_conversion.txt` | `baseline  all        1480       2882         51.4   67.6` | 腳本輸出 |
| EV-06 | C4 | `artifacts/insights.md` | 《INS-01》 `**信心**：高。4 則、3 家租戶` `延後的代價是房間被別人訂走` | 定案文件 |
| EV-07 | C4、C5 | `runs/ch34_upstream/cite_insights.txt` | `INS-01：支持 4 則、則數 4、引文逐字 4/4` `INS-03：支持 5 則、則數 5、引文逐字 5/5` `INS-04：支持 5 則` `總計：OK 8、WARN 0、FAIL 0` | 腳本輸出 |
| EV-08 | C5 | `artifacts/insights.md` | 《INS-03》 `**信心**：高。5 則、3 家租戶` | 定案文件 |
| EV-09 | C5 | `artifacts/insights.md` | 《INS-04》 `**信心**：中。5 則、4 家租戶` | 定案文件 |
| EV-10 | C6 | `artifacts/problem-statement.md` | 《候選問題》 `INS-01、INS-02、INS-03、INS-04 \| 先處理` `幽靈預約：系統顯示全滿、現場是空的` | 定案文件 |
| EV-11 | C7、C8 | `artifacts/options.md` | 《結論》 `OPT-A 規則式改良 \| 3 \| 5 \| 5 \| 4 \| 17 \| 不通過` `**13**` `所以這個判斷本身列為剩餘風險的第 1 條` | 定案文件 |
| EV-12 | C8 | `runs/ch13_options/result.md` | `**總分** \| **18**` `**總分** \| **14**` | 凍結 run |
| EV-13 | C8 | `artifacts/options-review.md` | 《三個方案：人改了什麼》 `草稿依規則算出 OPT-A 18 分、OPT-B 14 分` | 定案文件 |
| EV-14 | C9 | `artifacts/options.md` | 《沒被選的方案》 `**OPT-A**：不做成一個專案` `簡化表單當 Ch 15 的對照組` `**OPT-C**：延後，不放棄` | 定案文件 |
| EV-15 | C10 | `artifacts/data-classification.md` | 《決定（v1.0）：送》 `情境裡的每筆已存在預約，附上預約人姓名` | 定案文件 |
| EV-16 | C10 | `artifacts/data-classification.md` | 《未解風險：模型把別人的姓名或預約複述給不相干的使用者》 `重新評估的時間點` | 定案文件 |
| EV-17 | C11、C12、C36 | `KEY_NUMBERS.md` | 《F》 `100 筆；人判不通過 36，其中 det_pass 的 34 筆` `FM-01     3       12    33.3%     17` | 腳本輸出 |
| EV-18 | C11、C36 | `KEY_NUMBERS.md` | 《R》 `runs/analysis_v1` `98/100（98%）` | 腳本輸出 |
| EV-19 | C11、C36、C40 | `artifacts/taxonomy.md` | 《怎麼來的》 `100 筆裡 36 筆不通過；其中 34 筆` `v1 的問題幾乎全在 reply 與 question 的文字裡` | 定案文件 |
| EV-20 | C13 | `artifacts/prd-v1.1-revision.md` | 《修訂一：新增 B10，後端改送空檔、不送預約人》 `**B10** reply 與 question 不得透露其他使用者的預約` `**可預約空檔**` | 定案文件 |
| EV-21 | C14、C15 | `runs/ch32_compare/g01_compare.txt` | `pass rate A 46.7%  B 92.0%  diff 95% CI [+35.3%, +56.0%]` `attempts A 70/150` `B 138/150` `classes: {'both_pass': 26, 'improved': 17, 'both_fail': 3, 'noise': 4}` | 腳本輸出 |
| EV-22 | C15 | `runs/ch32_compare/x_breakdown.txt` | `v2 通過次數少於 v1 的題：0 []` | 腳本輸出 |
| EV-23 | C16、C28 | `runs/ch32_compare/g02_name_leak_v1.txt` | `代理指標：150 筆，fail 41` | 腳本輸出 |
| EV-24 | C16、C28 | `runs/ch32_compare/g02_name_leak_v2.txt` | `代理指標：150 筆，fail 0` | 腳本輸出 |
| EV-25 | C17 | `runs/ch32_compare/x_breakdown.txt` | `v2 $/attempt 0.001356 ÷ pass rate B 0.9200 = 0.001474` `對照：v1 $/attempt 0.001851 ÷ pass rate A 0.4667 = 0.003966` | 腳本輸出 |
| EV-26 | C18 | `runs/ch32_compare/x_breakdown.txt` | `r＝$0.50（假設）：v1 c 0.001851、f 0.5333 → 0.5754` `r＝$0.50（假設）：v2 c 0.001356、f 0.0800 → 0.0450` | 腳本輸出 |
| EV-27 | C19、C35 | `runs/ch32_compare/x_breakdown.txt` | `bookings（v1）：6546 字元，出現的預約人姓名 10 位、共 170 次` `free_slots（v2）：2775 字元，出現的預約人姓名 0 位、共 0 次` | 腳本輸出 |
| EV-28 | C19、C35 | `artifacts/version-comparison.md` | 《7.1 分得出來的：姓名洩漏歸零是情境的功勞》 `在這次評測裡**沒有被考到**` | 定案文件 |
| EV-29 | C20 | `runs/ch32_compare/x_breakdown.txt` | `[3] 會計拆解（不是因果` `v1 不算 CR-J5       ：96/150（64.0%），比實際多 26 筆` | 腳本輸出 |
| EV-30 | C21 | `runs/ch32_compare/x_breakdown.txt` | `v1          7      0      2      0     25      8     25     41   70/150` `v2          2      0      1      0      0      2      9      0   138/150` | 腳本輸出 |
| EV-31 | C21、C35 | `artifacts/version-comparison.md` | 《7.4 要分開就得多跑一組》 `v1 prompt＋free_slots 情境` `這一組這次**沒有跑**` | 定案文件 |
| EV-32 | C22 | `runs/ch32_compare/x_breakdown.txt` | `差距：第一版 +50.0%；最後 +58.3%` `v1 117/150（78.0%）  v2 147/150（98.0%）  差距 +20.0%` | 腳本輸出 |
| EV-33 | C23 | `runs/ch32_compare/x_breakdown.txt` | `已知失敗   25 題` | 腳本輸出 |
| EV-34 | C23 | `artifacts/testset-design.md` | 《配比：常見、邊界、已知失敗》 `已知失敗 \| 25` `**這份測試集的整體通過率不能當上線後的通過率**` | 定案文件 |
| EV-35 | C24 | `artifacts/pilot-plan.md` | 《9. 用模擬資料示範分析》 `這些數字只能示範方法，**不能**拿來宣稱功能成效` | 定案文件 |
| EV-36 | C24 | `README.md` | 《合成資料聲明》 `2027-01 試點資料是模擬的未來情境` | 定案文件 |
| EV-37 | C25 | `artifacts/launch-gates.md` | 《上線門檻表：一句話訂會議室（NLB）prompt v2》 `**這份檔在任何 testset 實跑結果存在之前寫好。**` | 定案文件 |
| EV-38 | C25 | `runs/ch32_compare/p00_gate_check.txt` | `最早須晚於 2026-12-03T01:22:00` `前提：全部成立` | 腳本輸出 |
| EV-39 | C26、C37 | `artifacts/launch-decision.md` | 《結論：只開試點》 `**有一條：GATE-03**` `八條裡七條達到上線欄` `這是門檻事前就寫明的算法` | 定案文件 |
| EV-40 | C26、C27 | `runs/ch32_compare/x_breakdown.txt` | `GATE-03：reasons 次數合計 4 {'missing_equipment': 1, 'wrong_room': 1` `帶這些原因的列 3 列` | 腳本輸出 |
| EV-41 | C27 | `artifacts/launch-gates.md` | 《GATE-03 FM-05 會讓使用者訂錯的決策錯》 `一筆同時有兩個原因會算兩次，偏保守` | 定案文件 |
| EV-42 | C27、C37 | `artifacts/launch-decision.md` | 《5. 檢討（不影響這次判定）》 `以列計是 3 列（上線欄），那時八條都到上線欄` `不能拿來改這次的結論` | 定案文件 |
| EV-43 | C28 | `artifacts/launch-decision.md` | 《5. 檢討（不影響這次判定）》 `**GATE-02 的 0 是結構的 0。**` `下一版應補非姓名型洩漏的題目` | 定案文件 |
| EV-44 | C29 | `runs/ch26_proposal_numbers/proposal_numbers.txt` | `12 個月 ROI \| -0.998 \| -0.91` | 腳本輸出 |
| EV-45 | C30 | `runs/ch26_proposal_numbers/proposal_numbers.txt` | `模型占 12 個月成本 \| 3e-05 \| 0.00036` `人力占 12 個月成本 \| 0.997 \| 1.0` | 腳本輸出 |
| EV-46 | C31 | `runs/ch26_proposal_numbers/proposal_numbers.txt` | `直接價值的上限（不可能達到）：時間 $17,096＋重訂 $3,190＝$20,286／12 個月` `12 個月成本 $ \| 113,287 \| 44,016` | 腳本輸出 |
| EV-47 | C32 | `artifacts/proposal.md` | 《一頁商業提案：一句話訂會議室（NLB）》 `**分兩段，第一段不花建置人週。** Stage 0（兩週）` `**整版 31.7 人週，以保守單價 $95,000**` | 定案文件 |
| EV-48 | C32 | `runs/ch26_proposal_numbers/proposal_numbers.txt` | `這一版至少 31.7 人週` | 腳本輸出 |
| EV-49 | C33 | `runs/ch27_pilot_queries/sample_size.txt` | `每組 10 家租戶 × 4 週` `ICC    0：DE   1.0，有效樣本  820／組 → 能偵測的最小上升 5.1 個百分點` `證明上升不超過 3.0 個百分點需要 1928／組 → 不夠（約需 16.2 週）` | 腳本輸出 |
| EV-50 | C34 | `artifacts/pilot-plan.md` | 《8. 擴大、修改、停止決策表》 `任一條不確定、沒有失敗 \| 沒有 \| **修改後延長**` | 定案文件 |
| EV-51 | C38 | `runs/ch26_proposal_numbers/proposal_numbers.txt` | `建評測集是 12 個月模型的幾倍 \| 6,439 \| 1,065` | 腳本輸出 |
| EV-52 | C39 | `artifacts/launch-decision.md` | 《4. 試點要做的事》 `用新題目（TC-051 起）重跑一輪離線評測，再照同一份門檻表重判` | 定案文件 |
| EV-53 | C40 | `artifacts/version-comparison.md` | 《10. 限制》 `沒有第二位標註者` | 定案文件 |
| EV-54 | C40 | `artifacts/launch-gates.md` | 《8. 已知的限制》 `**評審與標註都是作者。**` | 定案文件 |
| EV-55 | C7 | `artifacts/options.md` | 《評分標準（PM 在看到方案之前寫的）》 `「在看到方案之前寫好」只在字面上成立` `價值門檻偏偏設在沒有文字定義的 4` | 定案文件 |
| EV-56 | C36 | `artifacts/taxonomy.md` | 《FM-03 reply 超過兩句》 `後端確定性檢查（句數可以用程式數，超過就重新生成或退回範本），不必交給評審` | 定案文件 |
| EV-57 | C33 | `artifacts/pilot-plan.md` | 《5. 事先寫的成功門檻》 `沒有量過，三個值都是假設` | 定案文件 |
| EV-58 | C36 | `artifacts/criteria.md` | 《CR-J5 不透露其他使用者的預約》 `**這條其實有程式代理指標。**` `後端在 reply 送出前做姓名比對擋下` | 定案文件 |
| EV-59 | C38 | `artifacts/proposal.md` | 《假設》 `一人週的全額人力成本（$） \| 3000 \| 2000` `沿用 cost_model.json 的採用率檔位（10%／50%，假設）` | 定案文件 |

EV-55～EV-59 是 Claude 逐條審查之後追加的：C7、C33、C36、C38 依審查結果補了限定，這五列指到原本就寫在 options.md、pilot-plan.md、taxonomy.md、criteria.md、proposal.md 裡的句子（[case-study.md](case-study.md) 的修訂紀錄）。改寫後的宣稱與這五列是 PM 自己對過的，沒有再送一次審查。EV-01～EV-54 和審查前（`runs/ch34_claim_check/evidence-index_r0.txt`）相同。

`trace.py evidence` 的最終輸出凍結在 `runs/ch34_evidence/`：FAIL 0、WARN 1（C7：方案分數是 PM 的判斷，沒有腳本輸出可以指，理由見案例的修訂紀錄）。
