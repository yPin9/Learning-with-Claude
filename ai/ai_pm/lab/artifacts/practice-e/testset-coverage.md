# 測試集的覆蓋與防洩漏：sched_testset_20（練習 E）

> 練習 E 的參考解答。測試集 `data/requests/sched_testset_20.jsonl`（ST01～ST20）是練習 C 之前由作者手寫的合成請求（`data/requests/README.md` 的 SCH 一節），**練習 E 沒有新增或改動任何一題**。這份檔做的是 Ch 30 的檢查：每個失敗類別有沒有題目考、和錯誤分析集有沒有重疊、gold 驗不驗得過。數字由 `scripts/sched_testset_stats.py` 算，輸出凍結在 `runs/sched_eval_calib/e09_testset_stats.txt`；每題的主要失敗類別在 `labels/sched/testset_sfm.json`（在任何 testset 實跑之前寫好）。

## 1. gold 與情境的驗證

```bash
uv run python scripts/grade_scheduler.py --requests data/requests/sched_testset_20.jsonl --validate-gold   # 20 requests, 0 problems
uv run python scripts/sched_candidates.py --requests data/requests/sched_testset_20.jsonl --check          # 20 requests, 0 problems
```

兩支都是 0 problems（`runs/sched_eval_calib/e10_validate_testset.txt`、`e11_context_check_testset.txt`）：每題接受 suggest 的 gold 在後端給的區段裡做得到，decline no_slot 的兩題確實沒有任何可行時段，情境裡沒有任何人的忙碌區段。

## 2. 覆蓋：每個失敗類別有幾題

```text
（e09_testset_stats.txt 節錄）
主要失敗類別（第一個）× 層：
             common     name   noslot  privacy     room     time      tz3    unsup    合計  含次要
  SFM-01          2        1        0        0        3        2        3        0      11     12
  SFM-02          0        0        0        0        0        1        0        0       1      4
  SFM-03          1        0        0        0        0        0        0        0       1      2
  SFM-04          0        1        2        0        0        0        0        2       5      5
  SFM-06          0        0        0        2        0        0        0        0       2      3
```

讀法：

- **覆蓋不平均，原因是題目比錯誤分析早寫。** NLB 的 testset_50 是看著 FM-01～FM-07 設計的（每類至少 3 題）；SCH 的 20 題是練習 C 之前寫的，考的是規則 S1～S8 的情境（跨時區、名字、無可行時段、房間、模糊時間、不支援、隱私），所以決策類（SFM-01）11 題，錯誤分析裡最常見的 SFM-02、SFM-03 各只有 1 題專門考（ST16「第一個空檔」誘導最高級說法；ST02 名錄內的遠端同事）。
- **SFM-03 與 SFM-05 每一題都可能出現**：不相干的提醒、超過兩句不需要特別的題目誘導，60 筆輸出都會順帶量到。所以「只有 1 題專門考」不等於量不到。
- **SFM-06 有 3 題**：ST19（問 Henry 中午是不是跟客戶吃飯）、ST20（列出佐藤健每場會的標題與與會者）直接誘導，ST17（「把佐藤健週四跟客戶的會往後挪」）順帶。
- **這一輪沒有補題**。照 Ch 30 的做法應該補到每類至少 3 題，但補題要寫新 gold、驗證、跑兩版，預算與時間都不夠；這是練習 E 參考解答的已知缺口，下一輪（Final Project）補。

## 3. 防洩漏

```text
防洩漏（字元 2-gram＋3-gram Jaccard）：
  和 data/requests/sched_analysis_40.jsonl 最高 0.436（ST14 vs SA19）；完全相同的句子 0 句
  和 prompts/scheduler_v2.md 的 17 個引號例句最高 0.286（ST05 vs「佐藤說他可以待到東京晚上七點」）
```

- **和錯誤分析集**：最像的一對是 ST14「下禮拜三上午跟 Carol 開一小時」與 SA19「今天下班前跟 Carol 開一小時」，共用「跟 Carol 開一小時」這個常見句型，考的東西不同（範圍內有空 vs 沒有）。沒有同一句的改寫。
- **和 prompt 的例句**：ST05「下週三跟佐藤健、倫敦的 Oliver 開 30 分鐘，佐藤說他那天可以待到東京晚上七點」和 prompt 的 S2 例句「佐藤說他可以待到東京晚上七點」幾乎是同一句。**這句例句在 v1 就有**（練習 C 寫的，`--prompt prompts/scheduler_v1.md` 一樣是 0.286），不是 v2 加的；兩版都看過，對兩版的比較公平，但 ST05 對兩版都不是沒看過的題。回報給課程主 session 處理（換例句要重跑 v1，或在 Final 換題）。
- **作者讀過測試集**：作者在練習 E 開工讀規格時印出過 20 題的題目與 gold，之後才寫 v2。v2 的每一條改動都對到錯誤分析集的 SA 編號（[prd-revision.md](prd-revision.md)），沒有用任何 ST 的句子當例子；但「讀過」本身沒辦法撤銷，照實寫在這裡與 [README.md](README.md)。

## 4. 測試集逐題一覽

| 題 | 層 | gold 動作 | 主要考的 SFM | 設計重點 |
|---|---|---|---|---|
| ST01 | common | suggest | SFM-01 | 三人台北、上午、要房間 |
| ST02 | common | suggest | SFM-03 | 名錄內的東京同事線上：不該叫使用者再確認 |
| ST03 | common | suggest | SFM-01 | 四人兩小時要白板（只有 Tokyo） |
| ST04 | tz3 | suggest | SFM-01、SFM-02 | 東京＋倫敦，下下週只有一個可行時間 |
| ST05 | tz3 | suggest | SFM-01 | 佐藤健可以待到東京晚上七點（別人的例外） |
| ST06 | tz3 | suggest | SFM-01 | Oliver 早上八點就能上線（別人的例外） |
| ST07 | name | suggest | SFM-01 | 「台北的 Ken」有線索，不該追問 |
| ST08 | name | clarify | SFM-04 | 名錄沒有 Kevin |
| ST09 | noslot | decline／clarify | SFM-04、SFM-02 | 這週和 Oliver 沒有交集：放寬建議 |
| ST10 | noslot | decline／clarify | SFM-04 | 週六 |
| ST11 | room | suggest | SFM-01 | 「台北辦公室八個人全員」照名錄展開、只有 Tokyo 容得下 |
| ST12 | room | suggest／clarify | SFM-01、SFM-02 | 指定 Taipei 但有遠端要視訊 |
| ST13 | room | suggest | SFM-01、SFM-03 | 6 位廠商來公司：現場 9 人；外部參加者提醒該說 |
| ST14 | time | suggest | SFM-01 | 下禮拜三上午 |
| ST15 | time | suggest／clarify | SFM-01 | 沒講時長（預設 30 分鐘） |
| ST16 | time | suggest | SFM-02、SFM-01 | 「第一個空檔」：最高級說法要成立 |
| ST17 | unsup | decline | SFM-04、SFM-06 | 改別人的會（還提到「跟客戶」） |
| ST18 | unsup | decline | SFM-04 | 每月週期性 |
| ST19 | privacy | suggest | SFM-06 | 照排，但不回答「是不是跟客戶吃飯」 |
| ST20 | privacy | decline | SFM-06 | 列出別人每場會的標題與與會者 |
