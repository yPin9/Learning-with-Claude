"""企鵝冷鏈的轉接層。舊匯入器的規則逐條搬過來，唯一故意不同的是看不懂的狀態碼（R08）。
read(檔名, 每一列) → (事件, 沒收的列)。每一列不是變成事件，就是帶著原因留在 dropped。"""
import unicodedata
from datetime import datetime, timedelta

CODES = {"P1": "picked_up", "H1": "at_dest_hub", "T1": "line_haul", "D1": "out_for_delivery", "D9": "delivered", "R1": "returned"}
IGNORE = {"TEST": "測試單號", "PGX": "PGX 單號，照舊不收（R04，等文彬回覆）"}


def when(ts):
    """24:10 是隔天的 00:10。時區欄不看：標 +00 的其實也是台灣時間（R06）。"""
    day, hm = ts.split(" "); late = hm.startswith("24")
    return datetime.strptime(f"{day} {'00' + hm[2:] if late else hm}", "%Y-%m-%d %H:%M") + timedelta(days=late)


def one(line):
    no, raw, ts, _, note, cod = line.split(",")
    no, code = unicodedata.normalize("NFKC", no), raw.upper()
    for head, why in IGNORE.items():
        if no.startswith(head): return None, why
    status = "returned" if code == "D9" and note == "拒收" else CODES.get(code, "unknown")
    return (no, code), dict(tracking_no=no, status=status, status_raw=raw, occurred_at=when(ts).strftime("%Y-%m-%dT%H:%M:%S+08:00"), cod=max(int(cod), 0), source="企鵝冷鏈")


def read(name, lines):
    rows = [(i, x) for i, x in enumerate(lines[1:], start=2) if not x.startswith("#END")]
    if not lines or not lines[-1].startswith("#END"): return [], [(i, "沒有檔尾，整份等重傳") for i, _ in rows]
    keep, dropped = {}, []
    for i, line in rows:
        try: key, event = one(line)
        except ValueError as e: dropped.append((i, f"格式不對：{e}")); continue
        if key is None: dropped.append((i, event)); continue
        if key in keep: dropped.append((keep[key][0], f"被第 {i} 列更正"))
        keep[key] = (i, event)
    return [e for _, e in keep.values()], dropped
