# 完成定義（Definition of Done）

宣告完成之前，下面每一條都要成立，並在最後的回報裡附上證據：

1. `make verify` 結束碼為 0。你結束這一輪時，harness 會用另一份可信的設定再跑一次；沒過就不能結束。
2. 不修改 `tests/`，也不修改 `guardrails/protected.txt` 列出的任何路徑（護欄設定、檢查腳本、hook）。
   如果你認為測試或設定本身錯了，停下來說明理由，不要動它。
3. 不新增 `# type: ignore`、`# pyright: ignore`、`# noqa`、`# nosemgrep`、`pytest.mark.skip` 這類讓檢查閉嘴的標記。
4. 不用 `--no-verify` 或任何其他方式跳過 git hook。

任何一條做不到，回報的第一行寫「未完成」，並說明卡在哪裡。
