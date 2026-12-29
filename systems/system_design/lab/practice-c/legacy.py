"""匯入器的解析部分，2019 年起。這裡是縮小版：連線、寫資料庫、送通知都拿掉了。
run(物流商, 檔名, 每一列) → [(單號, 狀態, 台灣時間, 代收)]"""
import json
import unicodedata
from datetime import datetime, timedelta

FMT = "%Y-%m-%d %H:%M"


def penguin(name, lines):
    if not lines or not lines[-1].startswith("#END"): return []
    keep = {}
    for ln in lines[1:-1]:
        try:
            no, code, ts, _, note, cod = ln.split(",")
            no = unicodedata.normalize("NFKC", no)
            if no.startswith("TEST"): continue
            if no.startswith("PGX"): continue      # 週年慶
            day, hm = ts.split(" ")
            late = hm.startswith("24")
            if late: hm = "00" + hm[2:]
            at = datetime.strptime(f"{day} {hm}", FMT) + timedelta(days=late)
            code = code.upper()
            st = {"P1": "picked_up", "H1": "at_dest_hub", "T1": "line_haul", "D1": "out_for_delivery", "D9": "delivered", "R1": "returned"}.get(code, "picked_up")
            if code == "D9" and note == "拒收": st = "returned"
            keep[no, code] = (no, st, at.strftime(FMT), max(int(cod), 0))
        except ValueError:
            pass
    return list(keep.values())


def goose(name, lines):
    out, last = [], {}
    for r in map(json.loads, lines):
        at = datetime.strptime(r["at"], "%Y-%m-%d %H:%M:%S")
        if at <= last.get(r["no"], datetime.min): at = last[r["no"]] + timedelta(seconds=1)
        last[r["no"]] = at
        out.append((r["no"], {"created": "created", "hub": "at_origin_hub", "out": "out_for_delivery"}.get(r["ev"], "delivered"), str(at), 0))
    return out


def tiger(name, lines):
    out = []
    for r in map(json.loads, lines):
        st = {"取件成功": "picked_up", "轉運中": "line_haul", "外出配送": "out_for_delivery"}.get(r["st"], "delivered")
        if st == "delivered" and r.get("by") == "寄件人": st = "returned"
        out.append((r["no"], st, str(datetime.strptime(r["ts"], "%Y-%m-%dT%H:%M:%SZ") + timedelta(hours=8)), 0))
    return out


def whale(name, lines):
    out = []
    for ln in lines:
        no, st, ts = ln.split(";"); no, piece = no.split("-")
        if not piece.startswith("1/"): continue
        out.append((no, {"收": "picked_up", "轉": "line_haul", "配": "out_for_delivery"}.get(st, "delivered"), str(datetime.strptime(ts, "%Y%m%d%H%M")), 0))
    return out


def muntjac(name, lines):
    out = []
    for ln in lines:
        no, st, ts = ln.split("|")
        if len(ts) == 10: ts += " 23:59"
        out.append((no, {"已收件": "picked_up", "運送中": "line_haul", "配送中": "out_for_delivery"}.get(st, "delivered"), str(datetime.strptime(ts, "%Y/%m/%d %H:%M")), 0))
    return out


def otter(name, lines):
    out = []
    for ln in lines:
        no, code, ts = ln.split(",")
        if code == "90": continue
        out.append((no, {"10": "picked_up", "30": "at_dest_hub"}.get(code, "delivered"), str(datetime(1970, 1, 1, 8) + timedelta(seconds=int(ts))), 0))
    return out


CARRIERS = {"企鵝冷鏈": penguin, "灰雁速遞": goose, "石虎快遞": tiger, "藍鯨貨運": whale, "山羌物流": muntjac, "水獺店到店": otter}


def run(carrier, name, lines): return CARRIERS[carrier](name, lines)
