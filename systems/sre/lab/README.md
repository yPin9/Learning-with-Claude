# lab — 開演票務

全部指令從這個目錄執行。只用 Python 標準函式庫（uv 會準備 3.13）。所有資料是合成的。

| 指令 | 用途 |
|---|---|
| `bash ch00/doctor.sh` | 檢查工具 |
| `uv run python -m tests.selftest` | 共用模組的自我檢查 |
| `bash chNN/run.sh` | 重現那一章的輸出；需要叢集、Docker（Ch 31、33、35）或 openssl（Ch 32）而環境沒有時以 77 結束（那一段沒有測） |
| `uv run python data/gen_data.py --check` | 確認資料和產生器一致 |
| `uv run python -m srelab.svc --name order --port 9102 --down http://127.0.0.1:9101` | 手動開一個小服務 |
| `uv run python -m srelab.load --url http://127.0.0.1:9102/ --rate 50 --seconds 3` | 壓測（只打本機） |
| `bash cluster/up.sh sre-chNN`、`bash cluster/down.sh sre-chNN` | 建立、刪除本機叢集 |

## 共用模組 `srelab/`

- `sim.py`：`Sim`、`Server`、`Caller`、`Recorder`、`open_loop`、`closed_loop`、`pct`
- `resilience.py`：`backoff`、`RetryBudget`、`Breaker`、`Bulkhead`、`TokenBucket`、`AdaptiveThrottle`（時間由呼叫方傳入，模擬與真的服務共用）
- `onsale.py`：INC-25 的三層模型，`run(Setup(...))` 與 `table(out)`
- `slo.py`：`Series`、`sli`、`budget`、`used`、`burn`、`factor`、`firing`、`evaluate`
- `traffic.py`：2027 年 2 月每分鐘的三條旅程；`python -m srelab.traffic checkout > feb.csv` 可匯出
- `metrics.py`：`Registry`、`parse`、`quantile`
- `svc.py`、`load.py`：小服務與壓測器
- `kube.py`：迷你調和迴圈與排程器（模型，不是 Kubernetes）
- `data.py`：`rows("incidents")`、`deps()`

## 資料 `data/`

`incidents.csv`（26 起）、`actions.csv`（39 項行動項）、`alerts.csv`（八週的告警）、`changes.csv`（十二週的變更）、`months.csv`（十二個月的旅程月結）、`expiry.csv`、`backups.csv`、`toil.csv`、`costs.csv`、`deps.json`、`inc25/`（聊天紀錄、每分鐘指標、檢討草稿）
