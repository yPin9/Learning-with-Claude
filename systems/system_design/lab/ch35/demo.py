"""半年後：新同事加一支回填腳本；再把日期往後撥，看例外自己到期。"""
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from ch35.fit import HERE, judge, show

BACKFILL = '''from ..db import query


def fix(tenant):
    query("UPDATE events SET status = 'returned' WHERE tenant_id = ? AND status = 'unknown'", (tenant,))
'''


def red(res): return [r for r in res if r["new"] or r["late"] or r["fixed"] or not r["n"]]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "shop"; shutil.copytree(HERE / "shop", root); (root / "jobs").mkdir(); (root / "jobs/__init__.py").write_text(BACKFILL, encoding="utf-8")
        print("[新同事加了 jobs，在事件表上跑回填] 只列紅的"); a = show(red(judge(date(2027, 2, 19), root, "合併前")))
    print("[什麼都沒改，日期變成 2027-05-03] 只列紅的"); b = show(red(judge(date(2027, 5, 3))))
    sys.exit(0 if (a, b) == (1, 1) else 1)
