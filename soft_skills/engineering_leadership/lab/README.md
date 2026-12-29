# lab：渡口科技的資料與工具

《工程領導》全課共用。公司、人物、數字、逐字稿全部是虛構或合成的，固定種子，可以重現。

```bash
cd soft_skills/engineering_leadership/lab
uv sync                                        # Python 3.12 + numpy、scipy，裝在 .venv/
bash ch00/run.sh                               # 檢查環境與資料
uv run python -m unittest discover -s tests    # 共用模組的測試
```

| 目錄 | 內容 |
|---|---|
| `data/` | 合成資料與產生器 `gen_data.py`；`transcripts/` 逐字稿、`docs/` 文件素材 |
| `ellab/` | 共用模組：讀資料、統計、交付指標、團隊模擬、人力成本、文件檢查 |
| `tools/` | `decision_check.py` 檢查決策紀錄、`verify_data.py` 檢查資料與埋好的訊號 |
| `answers/` | 埋在資料裡的訊號，做完練習 E 再看 |
| `chNN/`、`practice-x/`、`final/` | 各章腳本；`run.sh` 會印出教材裡貼的輸出 |

## 資料表

| 檔案 | 一列是什麼 | 要小心 |
|---|---|---|
| `people.csv`、`role_changes.csv`、`ladder.csv` | 一位工程組織的同事、一次職務變動、一個職級 | 人事表只記現況；薪資是虛構的 |
| `prs.csv`、`deploys.csv` | 一個變更、一次部署 | 時間是日曆小時，含夜間與週末；`ai_share` 是自己填的 |
| `work_items.csv` | 一件工作 | `finished` 空白＝期末還沒做完 |
| `reviews.csv`、`calibration.csv` | 一位評分者對一個面向的分數、一個人的校準前後 | 同事評分只抽三位 |
| `survey.csv`、`survey_questions.csv` | 一份匿名問卷、題目 | 少於 5 份的分隊結果不要公布 |
| `candidates.csv`、`interviews.csv` | 一位應徵者、一題分數 | 只有一個職缺、84 人 |
| `incidents.csv` | 一次事故 | 28 件，比較兩組時樣本很小 |
| `commitments.csv`、`forecasts.csv` | 一個對外承諾、你的一次預測 | 各 24 與 40 筆 |
| `calendar.csv` | 你行事曆上的一段 | 只有三週 |
| `finance.json` | 公司 2026-12-31 的財務摘要 | 單位是元 |
| `feedback.csv` | 一句回饋與人工標記 | 標記是作者判斷 |

先別打開 `answers/` 與各練習的 `solution/`。`verify_data.py` 不加 `--brief` 也會印出答案。
