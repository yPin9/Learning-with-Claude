"""逐句看「背景」：哪一句說得出是從哪裡來的？引用的編號真的存在嗎？
只認得四種編號：訪談 S03-A1、決定 D03、事故 INC-10、別份 ADR-0003。沒有編號不代表是假的，代表讀的人無從查起。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch32.adr_lint import load
from sdlab import costs

REF = r"S\d{2}-A\d+|INC-\d{2}|ADR-\d{4}|\bD\d{2}\b"


def known(folder):
    ids = {d["id"] for d in costs.read("decisions.csv")} | {i["id"] for i in costs.read("incidents.csv")}
    for f in Path("data/interviews").glob("*.md"): ids |= set(re.findall(r"S\d{2}-A\d+", f.read_text(encoding="utf-8")))
    return ids | {"ADR-" + p.name[:4] for p in Path(folder).glob("[0-9]*.md")}


def trace(path):
    """[(句子, 引用的編號, 不存在的編號)]"""
    a = load(path); ids = known(a["path"].parent); out = []
    for s in re.split(r"(?<=。)", a["sec"].get("背景", "").replace("\n", "")):
        if s.strip(): refs = re.findall(REF, s); out.append((s.strip(), refs, [r for r in refs if r not in ids]))
    if not out: raise ValueError(f"{path}：背景是空的，沒有東西可以查")
    return out


if __name__ == "__main__":
    for p in sys.argv[1:] or sys.exit("用法：給至少一份 ADR"):
        rows = trace(p); print(f"{p}：背景 {len(rows)} 句，說得出來源的 {sum(bool(r) and not bad for _, r, bad in rows)} 句")
        for s, refs, bad in rows:
            mark = "✗ 編號不存在 " + "、".join(bad) if bad else "、".join(refs) or "？"
            print(f"  [{mark}] {s[:30]}{'…' if len(s) > 30 else ''}")
