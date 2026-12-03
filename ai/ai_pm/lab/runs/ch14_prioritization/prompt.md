你是 PM 的助手。這個資料夾裡有：

- options.md：PM 定案的方案比較，選了 OPT-B「一句話訂會議室」，並從 OPT-A 嫁接了提案卡上的設備標示與時區顯示
- problem-statement.md、insights.md：PRB-01 的問題陳述與洞察卡（每張有信心：高／中／低）
- one-pager.md：先前定案的一頁需求（範圍與不做）
- key_numbers_excerpt.md：Part 2 的文字型 PoC（poc_v0，逐層結果）、成本、非確定性實測
- rice_reach.csv：`sql/rice_reach.sql` 在合成事件資料上算出的基準期（13 週）每週預約數，分群：all、mobile、remote_tz、equip_filter、city_named、city_named_remote、rebooked（每一群的定義寫在 rice_reach.sql 的註解裡，這裡也附上）
- rice_reach.sql：上面那份數字的查詢

任務：把 OPT-B（含嫁接）拆成 8–10 條需求，替每一條準備 RICE 的輸入，再用 MoSCoW 劃出第一版範圍、列 Kano 分類。

1. 需求編號 REQ-01 起。每條一句話，寫「系統要做到什麼」，不寫實作。至少要有一兩條是「有人會想要、但你認為第一版不該做」的，讓範圍有東西可以排除。
2. RICE 的輸入（**不要算 RICE 分數**，PM 會用腳本從你的表算）：
   - Reach：從 rice_reach.csv 挑一個分群，寫分群名稱；理由一句話。
   - Impact：只能用 0.25、0.5、1、2、3（極小、小、中、大、極大），理由寫出它作用在哪個阻礙或哪個指標。
   - Confidence：只能用 100%、80%、50%；依據是洞察卡的信心，和這條需求有沒有在 poc_v0 試跑過（哪一層、幾題過）。
   - Effort：人週，拆成「開發」與「建評測集」兩欄（評測集＝讓這條需求可以被測的題目與 gold；不需要模型的需求寫 0），全部標假設。
3. MoSCoW：每條標 Must／Should／Could／Won't（這一版）。Must 的判準是「少了它，第一版不能上線或會違反護欄」；每條沒進 Must 的都要寫排除或降級的理由。
4. Kano：每條標 必要（must-be）、一維（one-dimensional）、魅力（attractive）、無差異（indifferent）之一。Kano 本來要用問卷（每個功能問「有的話你覺得如何／沒有的話你覺得如何」）才分得出來，這裡沒有問卷，所以每一條都要寫你的推測依據，並標「推測，未經問卷」。
5. 最後寫三個框架各自可能在這份清單上騙人的地方（各 1–2 條），以及 AI 功能特有、RICE 沒抓到的排序因子。

輸出格式：

- 先給一張 CSV（放在 ```csv 區塊裡），欄位固定、依序為：
  `id,requirement,reach_segment,reach_reason,impact,impact_reason,confidence,confidence_reason,effort_build_pw,effort_eval_pw,moscow,moscow_reason,kano,kano_reason`
  欄位內有逗號就用雙引號包起來。confidence 寫 1.0、0.8、0.5。
- 再用 markdown 寫第 5 點。

規則：數字只能用這些檔案裡有的；人週一律是假設。用繁體中文。只讀檔，不要寫檔、不要執行指令。整份草稿（標題 `# 需求優先排序（草稿）`）直接寫在回覆裡，回覆裡不要有草稿以外的說明。
