# lab — 排程板與量測工具

```bash
cd web/modern_frontend/lab
npm ci                            # 依鎖定檔安裝，不跑套件的安裝腳本
npx playwright install chromium   # 下載瀏覽器（已經有就會跳過）
bash ch00/run.sh                  # 環境檢查
node tools/dev.ts                 # 打開排程板
```

| 路徑 | 用途 |
|---|---|
| `app/` | 排程板 v1：能用，但有 13 個問題。各章把修改放在自己的 `chNN/app/`，不改這裡 |
| `server/` | 假後端：規則、種子資料、即時事件；資料放記憶體，重開就還原 |
| `shared/` | 前後端共用的型別與時間函式 |
| `tools/` | `dev.ts` 開發、`build.ts` 打包、`stage.ts` 搭測試舞台、`trace.ts` 錄主執行緒、`repro.ts` 重現問題、`rsc.ts` Server Components |
| `answers/` | 問題清單與修正版。先自己做再看 |
| `chNN/run.sh` | 重跑該章全部輸出 |

常用指令：

```bash
node tools/dev.ts --seed large --latency 300      # 60 間會議室、每個請求慢 300 毫秒
node tools/repro.ts FE-07                         # 重現單一問題
node tools/repro.ts FE-07 --overlay ch27/app      # 疊上某章的修改再試一次
node tools/typecheck.ts ch27/app                  # 檢查疊上修改之後的型別
npx oxlint app/src                                # lint
```

疊加（overlay）的意思：先複製 `app/`，再用你的目錄蓋過去，在暫存目錄打包，結束就刪掉。
