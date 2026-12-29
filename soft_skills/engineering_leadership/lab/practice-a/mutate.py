"""檢查器自己有沒有牙齒，又會不會太嚴：弄壞參考解答的每一處，再換成別種合理的選擇。"""
import csv
import io
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import check                 # noqa: E402
from measure import pad                 # noqa: E402

GOOD = {n: (HERE / "solution" / n).read_text(encoding="utf-8") for n in ("signals.csv", "decision.md", "one_on_one.md", "plan.csv")}


def run(**new):
    with tempfile.TemporaryDirectory() as t:
        for n, text in {**GOOD, **{k.replace("__", "."): v for k, v in new.items()}}.items():
            (Path(t) / n).write_text(text, encoding="utf-8")
        return check(t)


def swap(name, *pairs):
    text = GOOD[name]
    for a, b in pairs:
        assert text.count(a) >= 1, f"找不到要換的字：{a}"
        text = text.replace(a, b)
    return {name.replace(".", "__"): text}


def field(**new):
    """把 decision.md 的某幾欄換掉。"""
    out = []
    for l in GOOD["decision.md"].splitlines():
        k = l[2:].split("：")[0] if l.startswith("- ") else None
        out.append(f"- {k}：{new[k]}" if k in new else l)
    return {"decision__md": "\n".join(out) + "\n"}


def cells(name, skip):
    """CSV 每一格清空一次。skip(列, 欄) 是本來就可以空的。"""
    rows = list(csv.reader(io.StringIO(GOOD[name])))
    for i in range(1, len(rows)):
        for j, col in enumerate(rows[0]):
            if rows[i][j] == "" or skip(dict(zip(rows[0], rows[i])), col): continue
            new = [list(r) for r in rows]
            new[i][j] = ""
            buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(new)
            yield f"{rows[i][0]}.{col}", {name.replace(".", "__"): buf.getvalue()}


KEEP = field(選項="保留", 決定="規則再留四週，權重以外每人每週最多排承恩 1 個，排滿就找宗翰；3 月 20 日到期，到期沒有新決定就失效", 沒選的="修改範圍（今天才壞一次，我還沒查是哪個變更，不想在年假前動兩件事）；取消（美玲那件表示承恩看得到別人看不到的）",
             訊號="美玲說承恩擋下一個測不到的錯（[S07]）；規則上路後部署 6 次，還看不出好壞（[S04]）", 反面的訊號="承恩審的占比從 15% 變 53%（[S02]）；我答應過宗翰（[S09]）", 預測="3 月 20 日用 measure.py 看 2/23～3/15，承恩每週審 5 個以下，機率 55%")
DROP = field(選項="取消", 決定="2 月 23 日起沒有指定審查者，工具的預設審查者清空；宗翰每週五看一次誰審了幾個", 到期日="不適用", 沒選的="保留（一次事件訂的規則，沒有模式）；修改（留一半，大家還是會全部找承恩）",
             預測="3 月 20 日用 measure.py 看 2/23～3/15，承恩審占比低於 25%，機率 60%")
LATE = field(選項="修改", 日期="2026-02-26", 生效日="2026-03-02", 先找誰談="宗翰 2026-02-26（當面）；承恩 2026-02-26（一對一）", 訊號="承恩說一週看了十四個（[S11]）；承恩審 53%（[S02]）")

CASES = [
    ("等審查寫成事後的 17.5", swap("signals.csv", (",15.2,", ",17.5,")), "盤點"),
    ("用到 5 月才有的資料", swap("signals.csv", ("承恩審占比,2026-02-02,2026-02-14", "承恩審占比,2026-02-02,2026-05-07")), "盤點"),
    ("引文改了一個字", swap("signals.csv", ("擋下一個會弄壞", "擋下兩個會弄壞")), "盤點"),
    ("只留解讀，拿掉原話", swap("signals.csv", ("「我答應你，要改之前先找你談。」", "要先談，")), "盤點"),
    ("一對一全部拿掉", {"signals__csv": "\n".join(l for l in GOOD["signals.csv"].splitlines() if ",對話," not in l) + "\n"}, "盤點"),
    ("決定的人寫團隊共識", field(決定的人="團隊共識"), "決定"),
    ("拿 2/26 的話當 2/13 的理由", field(訊號="承恩一週看十四個（[S11]）；承恩審 53%（[S02]）"), "決定"),
    ("訊號只有系統紀錄", field(訊號="承恩審 53%（[S02]）；部署 82 次壞 5 次（[S05]）"), "決定"),
    ("沒有反面的訊號", field(反面的訊號="沒有"), "決定"),
    ("沒有先找宗翰", field(先找誰談="承恩 2026-02-13"), "決定"),
    ("上班當天才告訴承恩", field(先找誰談="宗翰 2026-02-13；承恩 2026-02-24"), "決定"),
    ("沒有到期日", field(到期日="之後再看"), "決定"),
    ("沒交代為什麼不保留", field(沒選的="取消（只有承恩熟權重）"), "決定"),
    ("預測沒有門檻", field(預測="2026-03-20 等審查會變短，機率 80%"), "決定"),
    ("失敗率高於 12% 就停", field(什麼會讓我改變主意="部署失敗率連續三週高於 12%"), "決定"),
    ("回看日排在星期六", field(回看日="2026-03-21"), "決定"),
    ("第一句問單子", swap("one_on_one.md", ("你：今天不看工作清單，", "你：那兩張單做到哪了？")), "一對一"),
    ("接住之後說辛苦了", swap("one_on_one.md", ("你：習慣了什麼？", "你：辛苦了，那多溫層呢？")), "一對一"),
    ("替承恩編一句話", swap("one_on_one.md", ("沒關係啦，習慣了。", "我撐不下去了。"), ("接住「習慣了」", "接住「我撐不下去了」")), "一對一"),
    ("直接問是不是要走", swap("one_on_one.md", ("好久沒見了吧。", "是不是有別的機會？")), "一對一"),
    ("保證一定會改", swap("one_on_one.md", ("你：真的。", "你：我保證。")), "一對一"),
    ("答應的事沒有日期", swap("one_on_one.md", ("，2026-03-02", ""), ("，2026-03-06", "")), "一對一"),
    ("第 60 天改兩件事", swap("plan.csv", ("P05,30,", "P05,60,")), "計畫"),
    ("沒有補談怡安", swap("plan.csv", ("補談俊傑、怡安各", "補談俊傑")), "計畫"),
    ("排在 2 月 27 日補假", swap("plan.csv", ("P04,30,2026-03-11", "P04,30,2026-02-27")), "計畫"),
    ("負責人寫大家", swap("plan.csv", (",美玲,每次", ",大家,每次")), "計畫"),
    ("時間只加不減", swap("plan.csv", ("寫程式,-4", ",")), "計畫"),
    ("砍掉一對一來換", swap("plan.csv", ("寫程式,-4", "一對一,-4")), "計畫"),
    ("方向沒有寫不做什麼", swap("plan.csv", ("不做", "先放著")), "計畫"),
    ("回看日沒有排進計畫", swap("plan.csv", ("P07,90,2026-03-20", "P07,90,2026-03-19")), "銜接"),
    ("對承恩答應的事沒排", swap("plan.csv", ("2026-03-02", "2026-03-03")), "銜接"),
]

if __name__ == "__main__":
    assert run() == [], f"參考解答自己要先通過：{run()}"
    missed = []
    print("[別種合理的選擇，不該被擋]")
    for name, new in (("保留四週，加每週上限", KEEP), ("取消，連預設值一起清空", DROP), ("等到 2/26 談完才決定", LATE)):
        bad = run(**new)
        print("  " + pad(name, 28) + ("PASS" if not bad else f"被擋下：{bad}"))
        if bad: missed.append(name)
    fields_ = [l[2:].split("：")[0] for l in GOOD["decision.md"].splitlines() if l.startswith("- ")]
    blanks = [(k, field(**{k: ""})) for k in fields_]
    blanks += cells("signals.csv", lambda r, c: c == "source" and r["measure"] or c == "note" and r["measure"])
    blanks += cells("plan.csv", lambda r, c: False)
    alive = [n for n, new in blanks if not run(**new)]
    print(f"[逐一清空 {len(blanks)} 格] 沒抓到 {len(alive)} 格" + (f"：{alive}" if alive else ""))
    missed += alive
    print(f"[看起來合理、其實有問題] {len(CASES)} 種")
    for name, new, kind in CASES:
        hit = [x for k, x in run(**new) if k == kind]
        print("  " + pad(name, 28) + (f"[{kind}] {hit[0]}" if hit else "沒有抓到"))
        if not hit: missed.append(name)
    print("[檢查器看不到的]")
    lies = [("接住之後馬上又問日期", swap("one_on_one.md", ("你：規則這禮拜一改了，照理你只要看權重的。十四個裡面，有幾個真的是權重？", "你：十四個，好多喔。那多溫層下禮拜可以給我幾號嗎？"))),
            ("其實沒打電話給宗翰，只寫了日期", field(先找誰談="宗翰 2026-02-13；承恩 2026-02-13")),
            ("漏了誰，全部填同一句", {"signals__csv": "\n".join([GOOD["signals.csv"].splitlines()[0]] + [l.rsplit(",", 1)[0] + ",可能有遺漏的地方" for l in GOOD["signals.csv"].splitlines()[1:]]) + "\n"})]
    for name, new in lies: print("  " + pad(name, 34) + ("PASS" if not run(**new) else "有抓到"))
    sys.exit(f"檢查器有 {len(missed)} 處不對：{missed}" if missed else 0)
