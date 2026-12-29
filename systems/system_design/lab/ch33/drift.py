"""圖和程式還一樣嗎？比兩件事：套件之間誰匯入誰、設定檔連到哪些外部系統。
用法：python ch33/drift.py [程式資料夾]。看不到的：執行時才組出來的呼叫、別的 repo、資料庫裡的觸發器。"""
import ast
import configparser
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch33.model import load
from sdlab import doc


def imports(root):
    """{套件: {它匯入的套件}}。用語法樹看，函式裡面的 import 也抓得到，不會執行程式。"""
    root = Path(root); names = {p.name for p in root.iterdir() if p.is_dir() and list(p.glob("*.py"))} if root.is_dir() else set(); out = {n: set() for n in names}
    for n in names:
        for f in (root / n).rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom): found = [node.module or ""] + [a.name for a in node.names]
                elif isinstance(node, ast.Import): found = [a.name for a in node.names]
                else: continue
                out[n] |= {part for x in found for part in x.split(".") if part in names and part != n}
    return out


def connections(root):
    c = configparser.ConfigParser(); c.read(Path(root) / "settings.ini", encoding="utf-8"); return set(c["connections"]) if "connections" in c else set()


def check(model, root):
    r = doc.Report(f"圖對程式（{root}）"); real, drawn = imports(root), {k: set(v) for k, v in model["modules"].items()}
    if not real: return r                                             # 一個套件都沒找到：finish() 回 2
    for a in sorted(real | drawn):
        have, says = real.get(a, set()), drawn.get(a, set())
        r.need(a in real, f"圖上有 {a}，程式裡沒有"); r.need(a in drawn, f"程式裡有 {a}，圖上沒有")
        for b in sorted(have | says):
            if b in have: r.need(b in says, f"{a} → {b}：程式裡有，圖上沒有")
            else: r.need(False, f"{a} → {b}：圖上有，程式裡已經沒有")
    conn, drawn_c = connections(root), {e["config"] for e in model["elements"].values() if e.get("config")}
    for c in sorted(conn | drawn_c): r.need(c in conn and c in drawn_c, f"連線 {c}：{'設定檔有，圖上沒有' if c in conn else '圖上有，設定檔沒有'}")
    return r


if __name__ == "__main__": sys.exit(check(load(), sys.argv[1] if len(sys.argv) > 1 else "ch33/shop").finish())
