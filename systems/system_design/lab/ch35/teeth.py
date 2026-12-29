"""每條規則弄壞一次，要變紅；再列出弄壞了卻還是綠的。"""
import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, ".")
from ch35.fit import HERE, code, judge, read, tighten

DAY = date(2027, 2, 19)


def run(edits, today=DAY, **kw):
    """edits：{檔案: (舊, 新)} 或 {檔案: 全文}。在副本上改，回傳 (結束碼, 哪些規則紅了)。"""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "shop"; shutil.copytree(HERE / "shop", root); m = Path(d) / "measures.csv"; shutil.copy(HERE / "measures.csv", m)
        for name, e in edits.items():
            p = m if name == "measures.csv" else root / name
            if isinstance(e, tuple): t = p.read_text("utf-8"); assert e[0] in t, (name, e[0]); e = t.replace(e[0], e[1], 1)
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(e, encoding="utf-8")
        res = judge(today, root, measures=m, **kw); return code(res), {r["rule"] for r in res if r["new"] or r["late"] or r["fixed"] or r["blank"] or not r["n"]}


NOTIFY, API, IMP = "notify/__init__.py", "api/__init__.py", "importer/__init__.py"
CASES = [("F1", "通知反過來匯入匯入器", {NOTIFY: ("import logging\n", "import logging\nfrom ..importer import STATUS\n")}),
         ("F2", "變更清單漏了租戶條件", {API: ("tenant_id = ? AND id", "id")}), ("F2", "SQL 改用字串組出來", {API: ('query("SELECT id', 'query(f"SELECT {after} id')}),
         ("F3", "匯入器的日誌加上姓名", {IMP: ('log.info("匯入一筆 parcel=%s", row["parcel_id"])', 'log.info("匯入一筆 %s", row["recipient"])')}),
         ("F4", "清單的等待改成 0 秒", {"settings.ini": ("wait_seconds = 10", "wait_seconds = 0")}), ("F4", "交易上限放寬到 60 秒", {"settings.ini": ("event_tx_seconds = 8", "event_tx_seconds = 60")}),
         ("F5", "拿掉 status_raw", {"contract.json": ('"status_raw"', '"raw"')}), ("F5", "status_confirmed 改成文字", {"contract.json": ('"boolean"', '"string"')}),
         ("F6", "p95 變成 487", {"measures.csv": (",406,", ",487,")}), ("F7", "每件成本變成 0.26", {"measures.csv": ("0.225", "0.26")}),
         ("F8", "量測停了一週", {"measures.csv": ("2027-02-18", "2027-02-11")}), ("F9", "這條的量測整列不見", {"measures.csv": ("F9,", "X9,")})]
BLIND = [("整個物件丟進日誌，裡面有電話", {IMP: ('log.info("匯入一筆 parcel=%s", row["parcel_id"])', 'log.info("匯入一筆 %s", row)')}),
         ("條件寫了，比的是自己", {API: ("tenant_id = ?", "tenant_id = tenant_id")}), ("status 的意思變了，型別沒變", {IMP: ('"到站": "at_dest_hub"', '"到站": "delivered"')}),
         ("個資的例外期間，天數變成 2,000", {"measures.csv": (",900,", ",2000,")})]


def main():
    bad = 0; assert run({})[0] == 0, "原本就該是綠的"
    for rule, name, e in CASES:
        c, red = run(e); ok = c and red == {rule}; bad += not ok; print(f"  {'變紅' if ok else '不對！'}  {rule} {name}")
    more = [("例外到期", run({}, date(2027, 7, 6))[1] >= {"F2", "F8", "F9"}), ("舊帳修好了卻還留在清單", run({NOTIFY: ("%s\", phone", "%s\", parcel_id")})[1] == {"F3"}),
            ("規則沒寫負責人", run({}, rules=[dict(r, owner="") for r in read(HERE / "rules.csv")])[0] == 1), ("程式資料夾是空的", code(judge(DAY, "ch35/沒有這個")) == 2)]
    for name, ok in more: bad += not ok; print(f"  {'變紅' if ok else '不對！'}  {name}")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "f.json"; shutil.copy(HERE / "frozen.json", f); tighten([dict(rule="F3", fixed=["notify：日誌寫了 phone"], new=["別的"])], f); left = json.loads(f.read_text("utf-8")); ok = "F3" not in left and len(left) == 2
        bad += not ok; print(f"  {'做到' if ok else '不對！'}  --tighten 刪掉修好的，沒有把新違規收進去")
    for name, e in BLIND: c, _ = run(e); print(f"  {'變紅' if c else '看不到'}  {name}")
    print(f"該變紅的 {len(CASES) + len(more)} 項，漏掉 {bad} 項"); sys.exit(bool(bad))


if __name__ == "__main__": main()
