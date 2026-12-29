"""先把圖補到和程式一致，再一次弄壞一處，看 drift 與模型檢查會不會變紅。"""
import copy
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
from ch33 import drift, model

BASE = model.load(); FIXED = copy.deepcopy(BASE)
FIXED["modules"]["reports"].append("importer")
FIXED["elements"]["redis"] = {"name": "快取（試用）", "kind": "資料", "tech": "Redis", "does": "還沒決定要不要用", "zone": "可用區 A", "config": "redis"}
FIXED["lines"].append({"from": "web", "to": "redis", "says": "試著存查詢結果", "how": "TCP", "waits": True})


def with_code(change):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "shop"; shutil.copytree("ch33/shop", root); change(root); r = drift.check(FIXED, root)
        return bool(r.bad) or not r.checked


def with_model(change): m = copy.deepcopy(BASE); change(m); return bool(model.check(m).bad)


def edit(root, name, extra): p = root / name / "__init__.py"; p.write_text(p.read_text(encoding="utf-8") + extra, encoding="utf-8")


assert not drift.check(FIXED, "ch33/shop").bad and not model.check(FIXED).bad
CASES = {"查詢頁偷偷匯入 notify": lambda: with_code(lambda r: edit(r, "tracking", "\nfrom ..notify import send\n")),
         "reports 不再匯入 importer，圖沒改": lambda: with_code(lambda r: (r / "reports/__init__.py").write_text("from ..db import query\n", encoding="utf-8")),
         "多一個套件": lambda: with_code(lambda r: ((r / "billing").mkdir(), (r / "billing/__init__.py").write_text("x = 1\n"))),
         "設定檔多一個連線": lambda: with_code(lambda r: (r / "settings.ini").write_text((r / "settings.ini").read_text(encoding="utf-8") + "kafka = k.internal\n", encoding="utf-8")),
         "程式資料夾是空的": lambda: with_code(lambda r: (shutil.rmtree(r), r.mkdir())),
         "線的標籤改成「使用」": lambda: with_model(lambda m: m["lines"][0].update(says="使用")),
         "有一個框沒有任何線": lambda: with_model(lambda m: m["elements"].update(x={"name": "分析平台", "kind": "外部", "does": "未來會用"}))}
BLIND = {"用字串組出名字再匯入": lambda: with_code(lambda r: edit(r, "tracking", "\nimport importlib\nsend = importlib.import_module('shop.' + 'not' + 'ify')\n"))}

miss = 0
for name, run in CASES.items(): hit = run(); miss += not hit; print(f"  {'變紅' if hit else '漏掉！'}  {name}")
for name, run in BLIND.items(): print(f"  {'變紅' if run() else '看不到'}  {name}")
print(f"該變紅的 {len(CASES)} 項，漏掉 {miss} 項"); sys.exit(bool(miss))
