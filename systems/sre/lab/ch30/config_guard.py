"""設定的三層檢查，加上「壞的進不來，舊的繼續服務」。

結構  讀得懂嗎？該有的都在、沒有不認識的名字、型別對、檔案不會太大
語意  值有道理嗎？上下限附理由，還有幾個欄位互相矛盾的情況
差異  和現在差多少？大改、刪除、關掉關鍵開關，要有另一個人點頭
"""
import json
import math
import os
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
MAX_BYTES = 2_000                                       # 現在的檔案兩百多 bytes，留了好幾倍
NUM, LIST, BOOL = "數字", "清單", "開或關"
FIELDS = {                                              # 欄位: (型別, 下限, 上限, 理由)
    "pay_timeout_seconds": (NUM, 8, 30, "付安的 p99.9 是 7.4 秒（Ch 22），再短會把正常的付款判成失敗"),
    "refund_batch_limit": (NUM, 1, 100, "一批退款超過 100 筆要人工核對（INC-10 重複退了 412 筆）"),
    "search.indexes": (LIST, 1, 10, "沒有索引，搜尋就是空白（INC-08）"),
    "search.page_size": (NUM, 1, 100, "一頁太多筆會拖慢活動頁"),
    "email_dns": (LIST, 1, 10, ""),
    "flags.pay_button": (BOOL, None, None, ""), "flags.card": (BOOL, None, None, ""),
    "flags.atm": (BOOL, None, None, ""), "flags.new_checkout": (BOOL, None, None, ""),
}
CRITICAL = {"flags.pay_button"}


def flat(d, head=""):
    out = {}
    for k, v in d.items():
        out.update(flat(v, f"{head}{k}.") if isinstance(v, dict) else {head + k: v})
    return out


def kind(v):
    if isinstance(v, bool):                             # Python 的 True 也算整數，要先擋
        return BOOL
    if isinstance(v, (int, float)) and math.isfinite(v):
        return NUM
    if isinstance(v, list) and all(isinstance(x, str) and x for x in v):
        return LIST
    return type(v).__name__


def structure(text):
    """回傳 (攤平的設定, 問題)。"""
    if len(text.encode()) > MAX_BYTES:
        return None, [f"檔案 {len(text.encode()):,} bytes，上限 {MAX_BYTES:,}"]
    if not text.strip():
        return None, ["檔案是空的"]
    try:
        doc = json.loads(text)
    except ValueError as e:
        return None, [f"讀不懂：第 {getattr(e, 'lineno', '?')} 行"]
    if not isinstance(doc, dict):
        return None, ["最外層不是一組設定"]
    new = flat(doc)
    bad = [f"少了 {k}" for k in FIELDS if k not in new] + [f"不認識 {k}" for k in new if k not in FIELDS]
    bad += [f"{k} 應該是{FIELDS[k][0]}，拿到 {kind(v)}" for k, v in new.items() if k in FIELDS and kind(v) != FIELDS[k][0]]
    return new, bad


def meaning(new):
    bad = []
    for k, (t, lo, hi, why) in FIELDS.items():
        n = len(new[k]) if t == LIST else new[k]
        if t != BOOL and not lo <= n <= hi:
            bad.append(f"{k} 是 {n}，應該在 {lo}～{hi}：{why}")
    if new["flags.pay_button"] and not (new["flags.card"] or new["flags.atm"]):
        bad.append("付款按鈕開著，卻沒有任何付款方式")
    if gone := {"spf", "dkim", "dmarc"} - set(new["email_dns"]):
        bad.append(f"寄信驗證少了 {'、'.join(sorted(gone))}：票券信會進垃圾郵件（INC-15）")
    return bad


def changes(old, new):
    """回傳 (差異, 其中哪些要第二個人點頭)。"""
    diff, big = [], []
    for k in FIELDS:
        a, b = old[k], new[k]
        if a == b:
            continue
        line = f"{k}：{a} → {b}"
        diff.append(line)
        if kind(a) == NUM and a and not 0.5 <= b / a <= 2 or kind(a) == LIST and set(a) - set(b) or k in CRITICAL and a and not b:
            big.append(line)
    return diff, big


def check(text, old=None, approved=False):
    """回傳 (能不能用, 設定, 停在哪一層, 原因)。"""
    new, bad = structure(text)
    if bad:
        return False, None, "結構", bad
    if bad := meaning(new):
        return False, None, "語意", bad
    if old and not approved and (big := changes(old, new)[1]):
        return False, None, "差異", [f"變動很大，要另一個人點頭：{x}" for x in big]
    return True, new, "通過", changes(old, new)[0] if old else []


class Store:
    """服務裡的設定。壞的進不來，最後一份正常的也寫進磁碟，重新啟動時用得到。"""
    def __init__(self, folder):
        self.good_file, self.now, self.refused, self.trial = Path(folder) / "last-good.json", None, 0, None

    def start(self, text):
        """啟動：新檔不行就用上次正常的；兩份都沒有才不啟動。"""
        if not self.offer(text, approved=True) and self.good_file.exists():
            ok, new, _, _ = check(self.good_file.read_text())
            self.now = new if ok else None
        if self.now is None:
            raise RuntimeError("沒有任何一份能用的設定，不啟動")
        return self

    def offer(self, text, approved=False):
        ok, new, self.where, self.why = check(text, self.now, approved)
        if not ok:
            self.refused += 1
            return False
        self.now, self.refused = new, 0
        self._keep(text)
        return True

    def _keep(self, text):
        fd, tmp = tempfile.mkstemp(dir=self.good_file.parent)
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, self.good_file)                 # 一次換掉，不會留下寫到一半的檔

    def try_out(self, text, clock, seconds):
        """先套用；seconds 內沒有人確認，就自己還原。"""
        ok, new, self.where, self.why = check(text, self.now, approved=True)
        if ok:
            self.trial, self.now = (self.now, clock + seconds, text), new
        return ok

    def confirm(self):
        self._keep(self.trial[2])
        self.trial = None

    def tick(self, clock):
        if self.trial and clock >= self.trial[1]:
            self.now, self.trial = self.trial[0], None


def edit(**change):
    """從正常的設定改幾個值。用 a__b 表示 a 底下的 b；值是 ... 表示刪掉。"""
    doc = json.loads((HERE / "good.json").read_text())
    for path, v in change.items():
        *head, last = path.split("__")
        d = doc
        for h in head:
            d = d[h]
        if v is ...:
            del d[last]
        else:
            d[last] = v
    return json.dumps(doc, ensure_ascii=False)


moved = json.loads(edit())
moved["indexes"] = moved["search"].pop("indexes")
BAD = {
    "INC-08 縮排錯一格，indexes 跑到外層": json.dumps(moved, ensure_ascii=False),
    "INC-08 的另一種：清單變成空的": edit(search__indexes=[]),
    "INC-12 付款按鈕被關掉": edit(flags__pay_button=False),
    "INC-15 整理時刪掉 dkim": edit(email_dns=["spf", "dmarc"]),
    "INC-21 付款逾時 30 → 3": edit(pay_timeout_seconds=3),
    "空檔": "",
    "寫到一半的檔": edit()[:120],
    "檔案突然變大": edit(search__indexes=[f"索引{i}" for i in range(400)]),
    "名稱打錯：pay_timeout_second": edit(pay_timeout_seconds=..., pay_timeout_second=20),
    "數字寫成文字：\"20\"": edit(pay_timeout_seconds="20"),
    "退款上限 50 → 5000": edit(refund_batch_limit=5000),
    "刷卡和轉帳都關": edit(flags__card=False, flags__atm=False),
}
FINE = {"付款逾時 30 → 20": edit(pay_timeout_seconds=20), "打開新的結帳流程": edit(flags__new_checkout=True),
        "暫停轉帳": edit(flags__atm=False), "多一個搜尋索引": edit(search__indexes=["活動", "場館", "藝人"])}


def main():
    good = (HERE / "good.json").read_text()
    old = check(good)[1]
    print(f"[三層檢查] {len(BAD)} 種壞設定")
    for name, text in BAD.items():
        ok, _, where, why = check(text, old)
        print(f"  {'放行！' if ok else '擋在' + where}　{name}\n        {why[0]}")
        assert not ok
    print(f"[正常的修改，不能被擋] {len(FINE)} 種")
    for name, text in FINE.items():
        ok, _, _, why = check(text, old)
        print(f"  {'通過' if ok else '誤擋'}　{name}")
        assert ok
    print("[大改要兩個人] 付款逾時 30 → 8")
    for who, name in ((False, "一個人送出"), (True, "另一個人看過依據，點頭")):
        ok, _, _, why = check(edit(pay_timeout_seconds=8), old, approved=who)
        print(f"  {'通過' if ok else '先擋著'}　{name}：{why[0]}")
    print("[看不到的] 改成合法、但今天剛好不對的值")
    for name, text in {"付款逾時 30 → 16，今晚付安特別慢": edit(pay_timeout_seconds=16), "新索引打錯字，「場館」寫成「場舘」": edit(search__indexes=["活動", "場館", "場舘"])}.items():
        print(f"  {'放行' if check(text, old)[0] else '擋下'}　{name}")
    with tempfile.TemporaryDirectory() as d:
        feed = [good, edit(pay_timeout_seconds=20), "", edit(search__indexes=[]), edit()[:120]]
        s, naive, crashed = Store(d).start(good), json.loads(good), False
        print("[壞設定進來的時候] 五分鐘送來一份設定")
        for i, text in enumerate(feed):
            s.offer(text)
            try:
                naive = json.loads(text)
            except ValueError:
                crashed = True
            simple = "當掉了" if crashed else "搜尋空白" if not naive["search"]["indexes"] else "正常"
            print(f"  第 {i * 5:2} 分　直接套用：{simple}　有保護：正常，付款逾時 {s.now['pay_timeout_seconds']} 秒" + (f"，已拒絕 {s.refused} 份" if s.refused else ""))
        again = Store(d).start("")
        print(f"[這時候機器重新啟動] 手上只有空檔 → 讀磁碟上最後一份正常的：付款逾時 {again.now['pay_timeout_seconds']} 秒")
        with tempfile.TemporaryDirectory() as empty:
            try:
                Store(empty).start("")
            except RuntimeError as e:
                print(f"[全新的機器，而且只有空檔] {e}")
        print("[先套用，60 秒內沒有人確認就還原]")
        s.try_out(edit(pay_timeout_seconds=12), clock=0, seconds=60)
        print(f"  第  0 秒：{s.now['pay_timeout_seconds']} 秒", end="")
        s.tick(59)
        print(f"　第 59 秒：{s.now['pay_timeout_seconds']} 秒", end="")
        s.tick(60)
        print(f"　第 60 秒：{s.now['pay_timeout_seconds']} 秒，自己回來了")


if __name__ == "__main__":
    main()
