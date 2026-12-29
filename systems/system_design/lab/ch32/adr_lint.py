"""檢查架構決策紀錄（ADR）的結構、取代鏈與過期。看不到內容好不好。
用法：python -m ch32.adr_lint [--today 2027-01-04] 資料夾或檔案…
其他章重用：from ch32.adr_lint import check, load
結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

SECTIONS = ["狀態", "背景", "決定", "後果", "檢查日", "觸發條件", "我們沒查證的事"]   # 前四段加標題是 Nygard 的五段
STATES = ["提案", "已接受", "已拒絕", "已棄用", "已被取代"]
LIVE = ("提案", "已接受")                 # 只有這兩種還需要檢查日
MAX_CHARS = 2_000                         # 約兩頁；Nygard 建議一到兩頁
MAX_GAP = 400                             # 下次檢查離上一次寫下的日期最多幾天，防止只改日期往後拖
DAY = r"\d{4}-\d{2}-\d{2}"
ID = r"ADR-(\d{4})"


def day(text):
    """文字裡第一個合法日期，沒有就回 None。2027-02-30 這種不算。"""
    for m in re.findall(DAY, text):
        try: return date.fromisoformat(m)
        except ValueError: pass


def field(text, name):
    """讀「名稱：值」這一行；沒有就回空字串。"""
    m = re.search(rf"^{name}：(.*)$", text, re.M)
    return m[1] if m else ""


def load(path):
    """讀一份 ADR，回傳欄位。缺的欄位是空值，不丟例外，讓檢查去報。"""
    path = Path(path); text = path.read_text(encoding="utf-8"); sec = doc.sections(text)
    first = text.lstrip().splitlines()[0] if text.strip() else ""
    m = re.match(rf"# {ID}：(.+)", first); status = sec.get("狀態", "")
    return dict(path=path, text=text, sec=sec, id=m[1] if m else "", title=m[2].strip() if m else "",
                state=next((s for s in STATES if status.startswith(s)), ""), since=day(status.split("\n")[0]),
                replaces=re.findall(ID, field(status, "取代")), replaced_by=re.findall(ID, field(status, "被取代")))


def files(paths):
    out = []
    for p in map(Path, paths):
        if not p.exists(): print(f"ERROR 找不到 {p}"); sys.exit(2)      # 路徑打錯不能當成沒事
        out += sorted(p.glob("[0-9]*.md")) if p.is_dir() else [p]
    return out


def check_one(a, today, need):
    sec, live = a["sec"], a["state"] in LIVE
    need(a["id"] and a["path"].name.startswith(a["id"]), "第一行要是「# ADR-NNNN：標題」，編號和檔名一致")
    for s in SECTIONS: need(sec.get(s), f"缺少「{s}」或是空的")
    need(a["state"], f"狀態要是其中之一：{'、'.join(STATES)}")
    need(a["since"], "狀態那一行沒有日期")
    need(len(re.sub(r"\s", "", a["text"])) <= MAX_CHARS, f"超過 {MAX_CHARS} 字，拆成兩個決定或移到設計文件")
    need(re.search(r"\d", sec.get("觸發條件", "")), "觸發條件沒有數字，事後怎麼講都對")
    unknown = sec.get("我們沒查證的事", "")
    need(unknown.strip(" -。\n") not in ("無", "沒有", "N/A"), "「我們沒查證的事」寫了沒有。多半是還沒問")
    if not live: return
    for line in unknown.splitlines():
        due = day(line.split("期限：")[1]) if "期限：" in line else None
        if due: need(due >= today or "結果：" in line, f"查證期限 {due} 已過，沒有寫結果：{line.strip('- ')[:18]}…")
    review = sec.get("檢查日", ""); nxt = day(field(review, "下次"))
    if not need(nxt, "檢查日要有一行「下次：YYYY-MM-DD」"): return
    need(nxt >= today, f"檢查日 {nxt} 已過 {(today - nxt).days} 天，沒有人更新")
    logs = [day(x) for x in review.splitlines() if x.startswith("- ")]
    last = max([d for d in [a["since"], *logs] if d], default=None)
    if last: need((nxt - last).days <= MAX_GAP, f"下次檢查離上一筆紀錄 {(nxt - last).days} 天，超過 {MAX_GAP}")


def check(paths, today, name="ADR"):
    """檢查一批 ADR。鏈會用同一個資料夾裡的全部檔案去對。"""
    r = doc.Report(name); picked = [load(p) for p in files(paths)]
    if not picked: return r                                      # 零份檔案：finish() 會回 2
    every = [load(p) for d in {a["path"].parent for a in picked} for p in files([d])]
    by_id = {a["id"]: a for a in every}
    for a in picked:
        need = lambda ok, msg, a=a: r.need(bool(ok), f"{a['path'].name}：{msg}")
        check_one(a, today, need)
        need(sum(b["id"] == a["id"] for b in every) == 1, f"編號 {a['id']} 重複")
        if a["state"] == "已被取代": need(a["replaced_by"], "已被取代，但沒寫被誰取代")
        for me, other, says in (("replaces", "replaced_by", "取代"), ("replaced_by", "replaces", "被取代")):
            for k in a[me]:
                b = by_id.get(k)
                if need(b, f"寫了{says} ADR-{k}，但找不到那一份"):
                    need(a["id"] in b[other], f"寫了{says} ADR-{k}，但對方沒有指回來")
                    old = b if me == "replaces" else a
                    need(a["state"] == "提案" or old["state"] == "已被取代", f"ADR-{old['id']} 有人取代了，狀態卻是「{old['state']}」")
    return r


def main(argv):
    today = date.today()
    if "--today" in argv: i = argv.index("--today"); today = date.fromisoformat(argv[i + 1]); del argv[i:i + 2]
    if not argv: sys.exit("用法：python -m ch32.adr_lint [--today YYYY-MM-DD] 資料夾或檔案…")
    return check(argv, today, " ".join(argv)).finish()


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
