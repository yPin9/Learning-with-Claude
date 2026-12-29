"""比對兩版契約的結構，列出會弄壞舊程式的改動。看得到形狀，看不到意思。"""
import copy
import sys

sys.path.insert(0, ".")
from sdlab import db

RESP = {"status": dict(type="str", null=False, enum=db.FLOW + ["returned", "unknown"]), "status_raw": dict(type="str", null=True),
        "occurred_at": dict(type="str", null=False), "received_at": dict(type="str", null=False), "delivered_at": dict(type="str", null=True)}
REQ = {"after": dict(type="str", required=False), "limit": dict(type="int", required=False, max=500)}


def response(old, new):
    """回應：我們給的，對方讀。少給、換型別、多了 null 會壞；多給通常沒事。"""
    for f, o in old.items():
        n = new.get(f)
        if n is None: yield "壞", f"{f} 不見了"; continue
        if n["type"] != o["type"]: yield "壞", f"{f} 型別 {o['type']} → {n['type']}"
        if n["null"] and not o["null"]: yield "壞", f"{f} 開始會是 null"
        for v in set(n.get("enum", [])) - set(o.get("enum", [])): yield "小心", f"{f} 多了值 {v}：對方有沒有處理不認得的值？"
    for f in new.keys() - old.keys(): yield "可以", f"多了 {f}"


def request(old, new):
    """請求：對方給的，我們讀。方向相反：要求變多、上限變小會壞。"""
    for f, n in new.items():
        o = old.get(f)
        if n["required"] and not (o and o["required"]): yield "壞", f"{f} 變成必填"
        if o and n.get("max", 0) < o.get("max", 0): yield "壞", f"{f} 上限 {o['max']} → {n['max']}"
        if o is None and not n["required"]: yield "可以", f"多了選填的 {f}"
    for f in old.keys() - new.keys(): yield "壞", f"不再接受 {f}"


def edit(base, **kw):
    x = copy.deepcopy(base)
    for f, v in kw.items():
        if v is None: del x[f]
        else: x[f] = {**x.get(f, {}), **v}
    return x


CASES = [
    ("多一個預計送達時間", response, RESP, edit(RESP, eta=dict(type="str", null=True))),
    ("received_at 改名 ingested_at", response, RESP, edit(RESP, received_at=None, ingested_at=dict(type="str", null=False))),
    ("狀態多一種 customs_hold", response, RESP, edit(RESP, status=dict(enum=RESP["status"]["enum"] + ["customs_hold"]))),
    ("沒有發生時間就給 null", response, RESP, edit(RESP, occurred_at=dict(null=True))),
    ("一頁上限 500 改成 100", request, REQ, edit(REQ, limit=dict(max=100))),
    ("查詢要指定物流商", request, REQ, edit(REQ, carrier=dict(type="str", required=True))),
    ("occurred_at 改放收到的時間", response, RESP, RESP),
    ("變更清單改成新的排前面", response, RESP, RESP),
    ("「已退回」改成要倉庫簽收才算", response, RESP, RESP),
]


def main():
    for name, how, old, new in CASES:
        found = list(how(old, new)); print(f"{name}：" + ("；".join(f"[{k}] {m}" for k, m in found) if found else "沒有發現差異"))
    missed = [c[0] for c in CASES if not list(c[1](c[2], c[3]))]
    print(f"最後 {len(missed)} 項形狀一模一樣，意思全變了；這個工具一項都看不到")


if __name__ == "__main__": main()
