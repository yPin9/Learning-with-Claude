"""八個存取模式 × 四種引擎：每個答案要讀多少。— 表示這種引擎不適合直接回答，只能全部翻一遍。"""
import json
import random
import sys

sys.path.insert(0, ".")
from ch10.engines import KV, Column, Inverted, Row, size
from sdlab import case, db
from sdlab.stats import table

con = db.build(5_000); rng = random.Random(case.SEED)
EV = [dict(zip(("id", "parcel", "tenant", "status", "at", "got", "loc"), r), carrier=c, pad="x" * 120) for *r, c in
      con.execute("SELECT e.*, p.carrier FROM events e JOIN parcels p ON p.id=e.parcel_id ORDER BY e.id")]
CITY, AREA, ROAD = ("台北市", "新北市", "台中市", "高雄市", "花蓮縣"), ("中正區", "三民區", "北屯區", "板橋區", "吉安鄉"), ("建國路", "中山路", "民生路", "和平路")
ADDR = {p: f"{rng.choice(CITY)}{rng.choice(AREA)}{rng.choice(ROAD)}{rng.randrange(1, 400)}號{rng.choice(('', '', '管理室代收', '放後門'))}" for p in range(1, 5_001)}
RAW = {e["id"]: rng.randbytes(450).hex() + "0" * 300 for e in EV}     # 1,200 bytes 的物流商原始訊息，一部分壓得動

row = Row(EV, dict(parcel=lambda r: r["parcel"], tenant_day=lambda r: (r["tenant"], r["status"], r["at"][:10])))
rawrow = Row([dict(id=k, raw=v) for k, v in RAW.items()], dict(id=lambda r: r["id"]))
addr = Row([dict(parcel=k, addr=v) for k, v in ADDR.items()], {})
parcels = Row([dict(zip(("id", "tenant", "no", "carrier", "name", "phone", "cod", "at"), r)) for r in con.execute("SELECT * FROM parcels ORDER BY created_at")], dict(tenant=lambda r: r["tenant"]))
col = Column(EV, ("parcel", "tenant", "status", "at", "got", "carrier")); rawcol = Column([dict(raw=v) for v in RAW.values()], ("raw",)); addrcol = Column([dict(addr=v) for v in ADDR.values()], ("addr",))
pcol = Column(parcels.rows, ("tenant", "at", "no"))
hist = {}
for e in EV: hist.setdefault(e["parcel"], []).append({k: e[k] for k in ("status", "at", "loc")})
kv, rawkv, addrkv = KV(hist), KV(RAW), KV(ADDR); inv = Inverted(ADDR)
P, T, DAY = 777, 3, "2026-12-20"
f = lambda b, n: f"{b / 1024:,.1f} KB／{n}"
bad = lambda b: f"— 全翻 {b / 1024:,.0f} KB"
allkv = kv.scan()[0]; cols = lambda c, w=None: f(*col.read(c, w))

A = [("1 查詢頁：一件的歷程", f(*row.by("parcel", P)[1:]), cols(("parcel", "status", "at")), f(*kv.get(P)), "—"),
     ("2 API：一件的最新狀態", f(*row.by("parcel", P)[1:]), cols(("parcel", "status", "at")), f(*kv.get(P)), "—"),
     ("3 後台：某店最近 50 件", f(*parcels.by("tenant", T, 50)[1:]), f(*pcol.read(("tenant", "at", "no"))), bad(allkv), "—"),
     ("4 會計：某店某天簽收", f(*row.by("tenant_day", (T, "delivered", DAY))[1:]), cols(("tenant", "status", "at", "parcel"), ("at", DAY, DAY + "~")), bad(allkv), "—"),
     ("5 月報：各物流商各狀態幾筆", f(*row.scan()[1:]), cols(("carrier", "status")), bad(allkv), "—"),
     ("6 月報：平均晚多久收到", f(*row.scan()[1:]), cols(("at", "got")), bad(allkv), "—"),
     ("7 客服：地址有「管理室」", f(*addr.scan()[1:]), f(*addrcol.read(("addr",))), bad(addrkv.scan()[0]), f(*inv.find("管理室")[1:])),
     ("8 工程：一筆原始訊息", f(*rawrow.by("id", 777)[1:]), f(*rawcol.read(("raw",))), f(*rawkv.get(777)), "—")]


def main():
    print(f"{len(EV):,} 筆事件、{len(ADDR):,} 件包裹；每格是「讀了多少／分幾次讀」")
    table(A, ["存取模式", "列存＋索引", "欄存", "鍵值（鍵＝包裹）", "倒排索引"], right=(1, 2, 3, 4))
    s = {}
    for e in EV: k = (e["at"][:10], e["carrier"], e["status"]); s[k] = s.get(k, 0) + 1
    summary = sum(size([*k, v]) for k, v in s.items())
    print(f"[先加彙總表] 每天一列的彙總表 {len(s):,} 列、共 {summary / 1024:,.0f} KB；模式 5 從 {row.pages * 8:,} KB 變成整張彙總表讀完，和欄存的 {col.read(('carrier', 'status'))[0] / 1024:,.0f} KB 比")
    print(f"[一筆事件要更新幾處] 列存 1 列＋2 個索引；欄存 {len(col.blocks)} 欄各一處；鍵值要把整包 {kv.get(P)[0]} bytes 讀出來改完寫回去")
    n = len(inv.find("管理室")[0]); print(f"[模式 7] 命中 {n:,} 件，占 {n / len(ADDR):.0%}；換成「花蓮縣吉安鄉和平路7」：{f(*inv.find('花蓮縣吉安鄉和平路7')[1:])}，命中 {len(inv.find('花蓮縣吉安鄉和平路7')[0])} 件")


if __name__ == "__main__": main()
