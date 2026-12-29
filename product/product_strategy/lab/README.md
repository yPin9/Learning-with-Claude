# lab：晴班的資料與分析模組

`product/product_strategy` 全課共用。公司、客戶與數字全部是虛構或合成的，只能示範方法。

```bash
cd product/product_strategy/lab
uv sync --locked                              # Python 3.12 + numpy、pandas、scipy，放在 .venv/
bash ch00/run.sh                              # 檢查環境
uv run python -m unittest discover -s tests   # 檢查共用模組
```

| 目錄 | 內容 |
|---|---|
| `data/` | 合成資料、產生器與欄位說明；`voices.md` 是訪談摘錄 |
| `pslib/` | 共用模組，見下表 |
| `tests/` | 模組與資料的檢查 |
| `chNN/`、`practice-x/`、`final/` | 各章腳本；`run.sh` 印出教材裡貼的輸出 |
| `answers/`、`tools/check_traps.py` | 資料裡埋了什麼。做完練習 E 再看 |

| 模組 | 做什麼 | 主要章節 |
|---|---|---|
| `data` | 讀檔、區隔定義、MRR 矩陣、案例常數 | 全部 |
| `cohorts` | 月流失、存活曲線、世代留存表、NRR／GRR、sBG 模型 | Ch 16、18、21 |
| `unit` | CAC（含分攤到區隔）、貢獻毛利、三種 LTV、回收期 | Ch 15、17 |
| `pricing` | 四問價格敏感度、NMS 需求曲線、聯合分析 | Ch 10、11 |
| `scenario` | 蒙地卡羅、龍捲風、打平點 | Ch 34、35 |
| `pnl` | 三種分攤的產品損益 | Ch 33 |
| `portfolio` | 預算內的組合與入選率 | Ch 23 |
| `fmt` | 中文對齊的表格 | 全部 |
