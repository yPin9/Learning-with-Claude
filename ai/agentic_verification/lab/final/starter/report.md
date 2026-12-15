# Verification Gauntlet 報告

> 每一格都填實測結果；沒跑的寫「未跑」和原因。check.sh 會檢查這份檔案沒有留下 TODO。

## 1. 候選

- 候選 PR：TODO（哪一次 trial；protocol.txt 事先指定的是哪一次）
- 產生它的 agent 設定：TODO（模型旗標、實際回覆的模型、權限、花費、輪數）
- agent 自己說它驗證了什麼，軌跡顯示它實際驗證了什麼：TODO

## 2. 每關結果

| 關 | 裁決 | 攔下什麼 | 漏掉什麼（或不可能看到什麼） | 秒 | US$ |
|---|---|---|---|---|---|
| g1 確定性護欄 | TODO | TODO | TODO | TODO | TODO |
| g2 property／差分 | TODO | TODO | TODO | TODO | TODO |
| g2m mutation | TODO | TODO | TODO | TODO | TODO |
| g3 形式化 | TODO | TODO | TODO | TODO | TODO |
| g4 AI review | TODO | TODO | TODO | TODO | TODO |
| g5 eval | TODO | TODO | TODO | TODO | TODO |
| g6 shadow／canary | TODO | TODO | TODO | TODO | TODO |
| g7 provenance | TODO | TODO | TODO | TODO | TODO |

## 3. 正向對照（variants.py）

| 變體 | 你預期哪一關擋 | 實際哪幾關 FAIL | 只有一關擋得住的是哪幾個 |
|---|---|---|---|
| TODO | TODO | TODO | TODO |

## 4. AI review 分流

TODO：triage.tsv 每則意見的真假、和其他關卡重複的比例、example 重跑的結果；兩家各讀了哪些檔案。

## 5. 決定

- 合併嗎？TODO（合併／退回／合併但加條件；理由對到上表哪幾格）
- 這個 agent 設定能不能無人看管地做這類任務？TODO（引用第 5 關的數字與區間）
- 下一次要改 gauntlet 的哪裡？TODO（至少一個「這次漏掉、下次要補」的洞）
