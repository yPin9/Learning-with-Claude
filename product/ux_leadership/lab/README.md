# lab：預約系統與檢查工具

`product/ux_leadership` 全課共用的實驗環境。所有公司、人物與數字都是虛構的，`data/` 裡是合成資料。

```bash
cd product/ux_leadership/lab
npm ci                               # 依 package-lock.json 安裝到 node_modules/
npx playwright install chromium      # 瀏覽器放在 Playwright 自己的快取目錄
uv sync                              # Python 3.12 + numpy、scipy，放在 .venv/
bash ch00/run.sh                     # 檢查環境
node app/server.mjs                  # 打開 http://127.0.0.1:8741
```

| 目錄 | 內容 |
|---|---|
| `app/` | 預約系統：零相依的 Node server 與故意做壞的前端 |
| `data/` | 合成資料與產生器；`interviews/` 是手寫的訪談稿 |
| `tools/` | `repro-issues.mjs` 重現埋好的問題、`check-chapter.mjs` 檢查章節格式 |
| `answers/` | 18 個問題的答案表，做完練習 C 再看 |
| `chNN/`、`practice-x/`、`final/` | 各章的腳本；`run.sh` 會印出教材裡貼的輸出 |

## 可以拿去用在自己產品的工具

都從 `lab/` 執行。每一支看不見什麼，寫在對應的章節裡，用之前先讀那一段。

| 指令 | 做什麼 | 出處 |
|---|---|---|
| `node practice-e/solution/gate.mjs --public DIR` | 九類體驗檢查收成一個可否合併的答案，支援豁免與基準線 | 練習 E |
| `node ch30/measure.mjs --budget DIR` | 量會議室頁的位移與卡頓，超過預算就失敗 | Ch 30 |
| `node ch20/lint.mjs [--render] 目錄或檔案` | 找預先勾選、羞辱式拒絕等黑暗模式 | Ch 20 |
| `uv run python practice-c/score.py 你的目錄` | 稽核報告對答案，算找到與漏掉的問題 | 練習 C |
| `uv run python practice-d/check.py 你的目錄` | 檢查 backlog 的證據、產能與順序 | 練習 D |
| `uv run python ch38/check_plan.py 計畫.csv` | 檢查 90 天計畫的證據、指標、負責人與停損條件 | Ch 38 |
| `uv run python final/check.py 你的目錄` | 檢查六份文件的編號、人日與數字接不接得上 | Final |

有些檢查把案例的頁面名稱與欄位寫死了，換到別的產品要先改選擇器。

先別打開：`answers/`、`practice-c/key.json`、各練習的 `solution/`，還有 `data/backlog.csv`（練習 C 前幾步之前）。它們會洩漏答案。
