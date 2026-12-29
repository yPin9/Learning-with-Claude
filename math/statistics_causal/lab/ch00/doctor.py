"""版本與工廠自我檢查。"""
import platform
import sys
import time
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
t0 = time.perf_counter()
from stlab import txt, world  # noqa: E402

print(f"python       {platform.python_version()}")
for name in ("numpy", "scipy", "pandas", "statsmodels"):
    print(f"{name:<12} {version(name)}")
rows = []
for name, make in world.CATALOG.items():
    df, truth = make()
    rows.append([name, f"{len(df):,}", len(df.columns), "封著" if truth else "無"])
print(txt.table(rows, ["資料", "列數", "欄數", "答案"]))
assert len(rows) == len(world.CATALOG) and all(r[3] == "封著" for r in rows), "有資料沒有產生出來"
print(f"載入與產生全部資料用了 {time.perf_counter() - t0:.1f} 秒", file=sys.stderr)
