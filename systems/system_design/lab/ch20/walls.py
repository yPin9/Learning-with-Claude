"""模組化單體的牆：只准引用別人的 public，只准碰自己的表。用 ast 讀程式碼，不執行。"""
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

OWNER = {"events": "importer", "parcels": "importer", "notices": "notify", "invoices": "billing", "tenant_daily": "reports"}
MAY_USE = {"importer": {"notify"}, "notify": set()}          # 誰可以用誰；沒有箭頭回來
WRITE = re.compile(r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+(\w+)", re.I)


def check(folder):
    r = doc.Report(folder)
    for f in sorted(Path(folder).glob("*.py")):
        me = f.stem
        for node in ast.walk(ast.parse(f.read_text("utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and (other := node.module.split(".")[0]) in MAY_USE and other != me:
                r.need(other in MAY_USE[me], f"{f.name}:{node.lineno} {me} 不該依賴 {other}")
                inside = node.module.split(".")[1:]
                r.need(not inside and [a.name for a in node.names] == ["public"], f"{f.name}:{node.lineno} 引用了 {node.module} 的內部，只能用 {other}.public")
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for t in WRITE.findall(node.value):
                    if t in OWNER: r.need(OWNER[t] == me, f"{f.name}:{node.lineno} {me} 直接改了 {OWNER[t]} 的表 {t}")
    return r


if __name__ == "__main__": doc.run(check)
