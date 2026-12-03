# 需求優先排序：人改了什麼

> 比較對象：Claude 的草稿 `runs/ch14_prioritization/result.md`（配方 P、claude-opus-5-5、Claude Code 2.1.333、2026-12-03，草稿裡的 CSV 在同一份檔案）與定案的 [prioritization.md](prioritization.md)、[prioritization.csv](prioritization.csv)。
> 審查者：作者扮演 PM（寫這門課的 Claude，不是真人 PM）。

## prompt 裡由 PM 給定的、由 Claude 提出的

| 項目 | 誰定的 |
|---|---|
| 需求數 8–10、至少一兩條該排除的；CSV 欄位；Impact 與 Confidence 的允許值；Effort 拆成開發與建評測集；Kano 要標「推測，未經問卷」 | PM 在 prompt 裡給定 |
| Reach 的分群（`sql/rice_reach.sql`）與每週數字 | PM 先寫好查詢、跑出結果，當作輸入 |
| 拆出哪十條需求、每條的 RICE 輸入、MoSCoW、Kano 與理由 | Claude 提出，PM 改了四條 |
| RICE 分數 | **兩邊都沒有手算**：prompt 要 Claude 不要算，定案由 `scripts/rice.py` 算 |
| 三個框架的盲點、AI 特有的排序因子 | Claude 提出，PM 補上 `rice.py` 算出來的發現 |

## 草稿 → 定案

1. **時區重算從 REQ-05 移到 REQ-03，REQ-05 從 Must 降為 Could。** 草稿的 REQ-05 把兩件事綁在一起：提案卡的雙時區顯示（嫁接自 OPT-A）和「系統用時區資料庫重算一次，不一致就不送出」。後者是護欄（時區換算錯誤 = 0）的確定性防線，前者是顯示。綁在一起，顯示就跟著搭上 Must。定案把重算併進 REQ-03（確定性檢查，開發 1.5 → 2 人週），REQ-05 只剩顯示（1 → 0.5 人週，Impact 1 → 0.5）。理由：REQ-04 的回覆已經寫出換算（行為規則 B1），雙欄顯示是增量。
2. **REQ-09 從「設備不符時的替代」擴大成「任何不可行時的替代」，Should → Must。** 草稿把 REQ-09 限在設備不符（Reach 用 `equip_filter`），並判 Should，理由是「護欄已由 REQ-03 守住，少了它只是婉拒、退回表單」。但已經定案的一頁需求，主要需求 2 寫明「沒有可行的就說明，並給同房換時段或同時段換房的替代」；而且「所有衝突都退回表單」正好把使用者送回 PRB-01 的老路。定案依行為規則 B4 改寫，Reach 改成 `all`（衝突占多少量不到，標明高估），判 Must。和已定案文件衝突時，要嘛照它，要嘛明寫推翻它的理由；草稿兩樣都沒做。
3. **REQ-04、REQ-07 補上一頁需求與行為規則裡的細節**：REQ-04 加「回覆寫出換算」（B1、一頁需求主要需求 3），REQ-07 加「只缺時長先抓一小時並說明」（B5）。CSV 新增 `source` 欄，每條需求標出來源（行為規則、產品規則、嫁接、使用者要求），之後 Ch 16 的 PRD 對得回來。
4. **Must 的條數沒變，組成變了**：草稿 Must 是 REQ-01～07，定案是 REQ-01、02、03、04、06、07、09。
5. **`rice.py` 算出來的兩個發現，草稿沒有**：
   - Must 占這一版工作量 92.7%，DSDM 建議不超過 60%。草稿在盲點一節寫了「Must 太多（10 條裡有 7 條）」，方向對，但只數條數。條數會騙人：工作量才是緩衝的單位。定案寫出兩條路，選「照 Must 的工作量排時間範圍（至少 31.7 人週）」，不選「降級湊比例」，並說明為什麼後者只是改標籤。
   - Must 的工作量有 44.7% 是建評測集。草稿提到評測集共用、先建起來後面變便宜，定案用數字講出它的量級。
6. **補「怎麼讀這張表」**：RICE 排名與 MoSCoW 不一致的三處（REQ-06 最後卻是 Must、REQ-05 排在 REQ-04 前面、REQ-08 排第 3），各寫一句為什麼。這是這一章要讀者練的判斷：不一致的地方就是要人決定的地方。
7. **Kano 補兩件事**：先講 Kano 本來要怎麼問（成對問題），再點出最可能猜錯的兩格（REQ-01 的魅力會退化、REQ-07 的無差異有前提），建議 Ch 15 的試用順便問成對的 Kano 題。
8. **照收的部分**：十條需求的切法；每條的 Reach 分群（除 REQ-09）、Impact、Confidence、Effort 與理由；REQ-06 雖然 Reach 小仍放 Must 的論證（重算抓不到這種錯）；REQ-10 的 Reach「不可信」照實標出；三個框架的盲點與 AI 特有因子（評測集共用、錯誤代價不對稱、非確定性落在自由文字、成本與延遲、資料分級是閘門、副作用護欄）。

## 檢查

- `uv run python scripts/rice.py artifacts/prioritization.csv`：10 列全部合規（exit 0）；[prioritization.md](prioritization.md) 裡的 RICE 表與工作量摘要是它的輸出原樣。
- `sql/rice_reach.sql` 的各分群和既有查詢對得上：all 6,293 與 MET-11 的分母相同；mobile 1,556、remote_tz 1,431、city_named 1,849、rebooked 319 與 `sql/rebook_by_segment.sql`、MET-11 的分子相同。
