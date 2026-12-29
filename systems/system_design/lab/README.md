# lab：可重現的系統模擬器

`systems/system_design` 全課共用。公司、人物、物流商與所有數字都是虛構的，`data/` 裡是固定種子的合成資料。

```bash
cd systems/system_design/lab
uv sync                       # 建 .venv/：Python 3.12，沒有第三方套件
bash ch00/run.sh              # 檢查環境，約 5 秒
uv run python -m unittest discover -s tests   # 共用模組與資料的測試
```

| 目錄 | 內容 |
|---|---|
| `sdlab/` | 共用模組：`case` 案例常數、`queueing` 排隊、`cachesim` 快取、`sharding` 分割、`costs` 成本、`db` SQLite 現況庫、`faults` 注入當機、`doc` 文件檢查、`stats` 百分位數與表格 |
| `data/` | 13 份 CSV、五份訪談、大象購物的需求附件；`gen_data.py` 可以重新產生 CSV |
| `tests/` | 模擬器對公式、對守恆；資料可重現 |
| `tools/` | `pg.sh` 用拋棄式容器跑 PostgreSQL；`pg_selftest.sh` 確認它能用 |
| `answers/` | 現況的 14 個設計問題。做完練習 C 再看 |
| `chNN/`、`practice-x/`、`final/` | 各章腳本；`run.sh` 印出教材裡貼的輸出 |

## PostgreSQL 是選配

只有 Ch 15、16、24、26 的一部分需要真的 PostgreSQL。裝好 Docker Desktop、Colima 或你慣用的容器工具，啟動後執行：

```bash
bash tools/pg_selftest.sh
```

第一次會下載映像 `postgres:18.7-alpine`。沒有容器工具時腳本會印 `SKIP` 並以結束碼 77 離開，意思是「沒有執行」，不是通過；那四章其餘的內容照樣能跑。

## 用的時候記得

- 模擬器適合比較選項的順序與量級，不能拿毫秒數去承諾正式環境。
- `prices.csv` 的單價是虛構的。換成自己的帳單單價再下結論。
- 重新產生資料會覆蓋 `data/*.csv`；內容應該一模一樣，不一樣代表有人改過產生器。
