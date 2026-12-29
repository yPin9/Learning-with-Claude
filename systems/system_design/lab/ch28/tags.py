"""標籤關卡：沒人認領的錢超過一成就變紅。標籤要對得到真的負責人，寫 misc 不算。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs, doc

OWNERS = {"db": "文彬", "app": "若薇", "platform": "阿倫", "data": "柏翰"}
FIX = {"物件儲存": "data", "日誌與監控": "platform", "跨區與 NAT 流量": "platform", "測試環境": "platform"}
LIMIT = .10


def unowned(rows): return sorted(((r["service"], int(r["ntd"])) for r in rows if r["team_tag"] not in OWNERS), key=lambda x: -x[1])


def check(rows, name):
    r = doc.Report(name)
    if not rows: return r
    total, bad = sum(int(x["ntd"]) for x in rows), unowned(rows); share = sum(v for _, v in bad) / total
    r.need(share <= LIMIT, f"{share:.0%} 的錢沒有人認領（上限 {LIMIT:.0%}）：" + "、".join(f"{k} {v:,}" for k, v in bad))
    for x in rows: r.need(int(x["ntd"]) >= 0, f"{x['service']} 是負的")
    return r


def main():
    dec = [r for r in costs.read("bill.csv") if r["month"] == "2026-12"]
    assert check(dec, "2026-12 現況").finish() == 1
    fixed = [{**r, "team_tag": r["team_tag"] or FIX.get(r["service"], "")} for r in dec]
    assert check(fixed, "四項補上負責人").finish() == 0
    assert check([{**r, "team_tag": r["team_tag"] or "misc"} for r in dec], "全部填 misc").finish() == 1
    assert check([], "空的帳單").finish() == 2


if __name__ == "__main__": main()
