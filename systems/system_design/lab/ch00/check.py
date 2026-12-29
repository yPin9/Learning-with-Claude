"""環境與資料檢查：版本、檔案、筆數。少一個就以 1 結束。"""
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab import costs

WANT = {"tenants": 1200, "hourly": 720, "latency": 10000, "bill": 108, "prices": 16, "changes": 536, "api_usage": 839,
        "carriers": 6, "vendors": 4, "incidents": 12, "decisions": 16, "tech": 12, "interview_scores": 180}
ok = sys.version_info[:2] == (3, 12)
print(f"Python {sys.version.split()[0]}，內建 SQLite {sqlite3.sqlite_version}")
bad = [f"{n}.csv 應有 {k} 列，實際 {len(costs.read(n + '.csv'))}" for n, k in WANT.items() if len(costs.read(n + ".csv")) != k]
print(f"資料檔 {len(WANT)} 份，共 {sum(WANT.values()):,} 列" if not bad else "\n".join(bad))
print("環境可用" if ok and not bad else "環境有問題")
sys.exit(0 if ok and not bad else 1)
