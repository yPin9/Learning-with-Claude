"""檢查器自己有沒有牙齒：把參考解答一次弄壞一處，每一處都必須被抓到。"""
import json
import shutil
import sys
import tempfile
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ch02.text import pad                             # noqa: E402
from check import check                               # noqa: E402

GOOD = HERE / "solution"


def leaves(x, path=()):
    """每一個可以清空的欄位。softened 是空的也合法（沒有退路），所以只清它裡面的值。"""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, (*path, k))
    elif isinstance(x, list) and x and isinstance(x[0], dict):
        for i, v in enumerate(x):
            yield from leaves(v, (*path, i))
    else:
        yield path


def put(d, path, value):
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value


def run(d, one=None, org=None):
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(GOOD, t, dirs_exist_ok=True)
        (Path(t) / "slo.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        for name, text in (("1-onepage.md", one), ("2-organizer.md", org)):
            if text is not None:
                (Path(t) / name).write_text(text, encoding="utf-8")
        return check(t)[0]


J = {"browse": 0, "checkout": 1, "gate": 2}
CASES = [  # (弄壞的地方, 路徑, 新的值, 應該由哪一類抓到)
    ("訂單目標改成 99.9%", ("journeys", 1, "target"), 0.999, "依賴"),
    ("訂單目標改成 99.8%", ("journeys", 1, "target"), 0.998, "重放"),
    ("訂單目標改成 100%", ("journeys", 1, "target"), 1, "表格"),
    ("查活動目標降到 99%", ("journeys", 0, "target"), 0.99, "重放"),
    ("入場目標降到 95%", ("journeys", 2, "target"), 0.95, "重放"),
    ("訂單改成 10 秒內算好", ("journeys", 1, "good_seconds"), 10, "規格"),
    ("入場改在伺服器量", ("journeys", 2, "measured_at"), "gate-server", "規格"),
    ("時間窗改成 30 天", ("window_days",), 30, "規格"),
    ("開賣混進平日計算", ("journeys", 1, "skip_onsale_hour"), False, "重放"),
    ("拿掉 AI 客服的退路", ("journeys", 0, "softened", 0, "works"), 0, "依賴"),
    ("退路排到檢視之後才做", ("journeys", 0, "softened", 1, "due"), "2027-12-31", "依賴"),
    ("一季最多一場沒達到", ("onsale", "rule"), "一季最多一場沒達到", "重放"),
    ("開賣目標降到 10%", ("onsale", "target"), 0.10, "重放"),
    ("開賣只停訂單服務", ("onsale", "services"), ["order"], "政策"),
    ("開賣沒達到就全部停", ("onsale", "services"), ["order", "seat", "payment", "report"], "政策"),
    ("名單當天才決定", ("onsale", "list_days_before"), 0, "政策"),
    ("28 天後自動恢復", ("onsale", "exit"), "28 天後自動恢復", "政策"),
    ("負責人寫全體", ("levels", 1, "owner"), "全體", "政策"),
    ("觸發條件寫成文字", ("levels", 0, "used"), "快用完時", "表格"),
    ("用掉兩成就停下", ("levels", 2, "used"), 0.2, "政策"),
    ("例外清單漏掉憑證", ("never_block",), ["退版", "修復可靠性", "安全修補"], "政策"),
    ("沒有資料當成正常", ("no_data",), "正常", "政策"),
    ("團體訂票照樣上", ("features", 1, "decision"), "上", "功能"),
    ("報表也跟著停", ("features", 2, "decision"), "等", "功能"),
    ("當天才說會延期", ("features", 1, "tell_by"), "2027-03-19", "功能"),
    ("合約和內部目標一樣", ("contract", "target"), 0.995, "政策"),
    ("合約不寫算式", ("contract", "formula"), "月可用率", "政策"),
]

if __name__ == "__main__":
    base = json.loads((GOOD / "slo.json").read_text(encoding="utf-8"))
    one, org = ((GOOD / n).read_text(encoding="utf-8") for n in ("1-onepage.md", "2-organizer.md"))
    assert run(base) == [], "參考解答自己要先通過"
    other = deepcopy(base)                            # 也不能太嚴：等級換名字、入場訂 99.8% 不靠退路，都是合理的答案
    for v, n in zip(other["levels"], "黃橙紅"):
        v["name"] = n
    other["onsale"]["level"], other["no_data"] = "紅", "橙"
    other["journeys"][2].update(target=0.998, softened=[])
    assert run(other, one=one.replace("入場驗票 99.9%", "入場驗票 99.8%")) == [], "合理的另一種答案被擋下來"
    missed, paths = [], list(leaves(base))
    for path in paths:
        if path[-1] == "skip_onsale_hour":
            continue                                  # 下面單獨測
        d = deepcopy(base)
        put(d, path, "")
        if not run(d):
            missed.append(".".join(map(str, path)))
    print(f"[逐一清空 {len(paths) - 1} 個欄位] 沒抓到 {len(missed)} 個" + (f"：{missed}" if missed else ""))
    print(f"[改成看起來合理、其實有問題的值] {len(CASES)} 種")
    for name, path, value, kind in CASES:
        d = deepcopy(base)
        put(d, path, value)
        hit = [x for k, x in run(d) if k == kind]
        print("  " + pad(name, 26) + (f"[{kind}] {hit[0]}" if hit else "沒有抓到"))
        if not hit:
            missed.append(name)
    docs = [("一頁裡的目標和表格不一致", {"one": one.replace("99.5%", "99.7%")}), ("一頁沒提沒測過的退路", {"one": one.replace("兩條都還沒測過，", "")}),
            ("對外用了內部的詞", {"org": org + "\n我們訂了 SLO。"}), ("對外答應 99.99%", {"org": org + "\n我們會做到 99.99%。"}),
            ("對外怪到個人", {"org": org + "\n是冠宇處理太慢。"}), ("對外文件是空的", {"org": ""})]
    print(f"[文件] {len(docs)} 種")
    for name, kw in docs:
        hit = [x for k, x in run(base, **kw) if k == "文件"]
        print("  " + pad(name, 26) + (f"[文件] {hit[0]}" if hit else "沒有抓到"))
        if not hit:
            missed.append(name)
    lie = deepcopy(base)                              # 已知的盲點：格式正確的謊話
    for j in lie["journeys"]:
        for x in j["softened"]:
            x.update(works=1, last_tested="2026-12-01")
    print("[檢查器看不到的] 退路全部寫成百分之百接得住、測試日期用編的 → " + ("PASS" if not run(lie) else "有抓到"))
    sys.exit(f"檢查器漏掉 {len(missed)} 種：{missed}" if missed else 0)
