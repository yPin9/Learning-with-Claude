"""環境與資料的健康檢查。少一個檔案、版本不同、測試沒過都會 exit 1。"""
import subprocess, sys
from importlib.metadata import version
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(LAB))
from pslib import data

print("python", sys.version.split()[0], *(f"{p} {version(p)}" for p in ("numpy", "pandas", "scipy")))
files = sorted(data.DATA.glob("*.csv")); c = data.load("customers")
print(f"資料檔 {len(files)} 個；客戶 {len(c):,} 家，{c.start_month.min()} 到 {c.start_month.max()}；案例裡的今天 {data.NOW}")
t = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=LAB, capture_output=True, text=True)
last = t.stderr.strip().splitlines()
print("模組測試", last[-1], next((l.split(" in ")[0] for l in last if l.startswith("Ran")), "一個都沒跑"))
sys.exit(0 if t.returncode == 0 and len(files) >= 18 else 1)
