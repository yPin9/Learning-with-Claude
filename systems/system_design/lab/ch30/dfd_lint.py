"""檢查資料流圖：跨過信任邊界的每一條線，都要說得出怎麼驗證、怎麼加密、怎麼留紀錄。
用法：python ch30/dfd_lint.py nodes.csv flows.csv
邊界由兩端的 zone 算出來，不讓人自己填「有沒有跨」。帳單上每一個付錢的服務，都要出現在圖上。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab import costs, doc

EMPTY = {"", "有", "是", "無", "OK", "待確認", "之後補", "不需要"}      # 這些字等於沒有回答；「不需要」要接冒號與理由
PUBLIC = "網際網路"
IGNORE = {"其他"}


def read(path):
    with open(path, encoding="utf-8", newline="") as f: return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def check(nodes, flows, name="資料流圖"):
    r = doc.Report(name); by = {n["node"]: n for n in nodes}
    if not flows: return r                                            # 一條線都沒有：finish() 回 2
    for f in flows:
        ends = [by.get(f["from"]), by.get(f["to"])]; label = f"{f['id']} {f['from']} → {f['to']}"
        if not r.need(all(ends), f"{label}：端點不在 nodes 裡"): continue
        if ends[0]["zone"] == ends[1]["zone"]: continue
        for col, what in (("auth", "怎麼驗證"), ("encrypt", "怎麼加密"), ("log", "怎麼留紀錄")):
            r.need(f[col] not in EMPTY, f"{label}：沒說{what}（寫的是「{f[col]}」）")
        if ends[1]["zone"] == PUBLIC: r.need(not f["pii"] or f["auth"] not in EMPTY, f"{label}：把 {f['pii']} 送給沒有驗證的人")
    used = {f[k] for f in flows for k in ("from", "to")}
    for n in nodes:
        r.need(n["node"] in used, f"{n['node']}：畫了，但沒有任何資料流進出")
        if n["keeps_pii"]:
            for col, what in (("keep_days", "留幾天"), ("delete_how", "怎麼刪"), ("owner", "誰負責")):
                r.need(n[col] not in EMPTY, f"{n['node']} 存了 {n['keeps_pii']}：沒說{what}")
    on_map = {s for n in nodes for s in n["bill"].split(";")}
    for service in costs.bill("2026-12"):
        if service not in IGNORE: r.need(service in on_map, f"帳單上有「{service}」，圖上沒有")
    return r


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit("用法：python ch30/dfd_lint.py nodes.csv flows.csv")
    sys.exit(check(read(sys.argv[1]), read(sys.argv[2]), sys.argv[2]).finish())
