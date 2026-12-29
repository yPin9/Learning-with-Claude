"""檢查練習 F 的交付。用法：uv run python practice-f/check.py practice-f/mine
看得到：行號和引句對不對得上、提示有沒有扣到分數、評分表和分數前後一不一致、信裡有沒有不該寫的話。
看不到：那句話撐不撐得起那個分數。和參考分數不同不會變紅。結束碼：0 通過、1 有問題、2 什麼都沒檢查到。"""
import re
import sys
from pathlib import Path

sys.path[:0] = [".", "practice-f"]
from ch39 import tape
from ch41 import anchors
from sdlab import doc

DIM = "釐清需求 量級 設計與取捨 失敗處理 溝通".split()
WHO = "13 14 15".split()
PARTS = "釐清 量級 最小設計 加壓 失敗與演進 收尾".split()
FACTS = {"答案多久變一次", "使用者在等哪件事", "讀還是改", "誰會拿到編號", "哪種錯會讓人損失", "尖峰能不能預測"}   # Ch 40 第四節
CAP = {"二": 3, "三": 2}                                                                                       # Ch 41 的提示上限
BANNED = r"經驗不足|其他候選人|別的候選人|另一位|更適合|熱情|個性|可惜|排名|幾分"
OLD = Path("ch41/rubric-good.md")

plain = lambda s: re.sub(r"[\W_]", "", s or "")                # 比對引句時不管標點與空白
lines = lambda p: Path(p).read_text(encoding="utf-8").splitlines()


def grade(t):
    t = (t or "").strip(); return int(t) if re.fullmatch(r"[1-4]", t) else None


def quoted(need, name, row, text, speaker):
    """行號存在、引句真的在那一行。回傳行號。"""
    n = re.fullmatch(r"\D*(\d+)\D*", row.get("行號", "")); n = int(n[1]) if n else 0
    if not need(1 <= n <= len(text) and "：" in text[n - 1], f"{name}：行號「{row.get('行號', '')}」不是一句發言"): return None
    q = plain(row.get("那句話")); need(len(q) >= 3 and q in plain(text[n - 1]), f"{name}：第 {n} 行沒有這句「{row.get('那句話', '')}」")
    if grade(row.get("分數")) in (3, 4): need(f"] {speaker}：" in text[n - 1], f"{name}：給了 {row['分數']} 分，引的卻不是{speaker}說的話")
    return n


def rubric(path): return {(r["面向"], k): r.get(k, "") for t in doc.tables(Path(path).read_text(encoding="utf-8")) if "面向" in t[0] for r in t for k in "1234"}


def check(folder):
    d = Path(folder); r = doc.Report(d.name); need = r.need
    if not (d / "score.md").exists(): return r
    text = (d / "score.md").read_text(encoding="utf-8"); sec = {k[0]: v for k, v in doc.sections(text).items() if k}
    rows = lambda k: next(iter(doc.tables(sec.get(k, ""))), [])
    # 一、自己那一場
    me = {x["面向"]: x for x in rows("一")}
    try:
        parts, turns, end = tape.load(d / "tape.md"); mine = lines(d / "tape.md"); said = [t for t in turns if t[1] == "你"]
        need([p for p, _ in parts] == PARTS, f"tape.md 的段落要是六段：{'、'.join(PARTS)}"); need(25 <= end <= 60, f"tape.md 只有 {end:.0f} 分鐘，要真的走完一場（25 到 60 分）")
        need(len(said) >= 10, f"tape.md 只有 {len(said)} 句是你說的，至少 10 句"); need(any(g for _, _, g in said), "tape.md 沒有任何標記，ch39.tape 數不到東西")
        for k in DIM:
            x = me.get(k, {}); need(grade(x.get("分數")), f"自評「{k}」沒有 1 到 4 的分數"); quoted(need, f"自評「{k}」", x, mine, "你"); need(x.get("下次改什麼"), f"自評「{k}」沒寫下次改什麼")
    except (OSError, ValueError) as e: need(False, f"tape.md 讀不出來：{e}")
    # 二、第一輪
    first = {(x["候選人"], x["面向"]): x for x in rows("二")}; score, tapes, caps = {}, {}, {}
    for w in WHO:
        tapes[w] = T = lines(f"practice-f/tape-{w}.md"); used = set()
        for level, k in re.findall(r"〔提示(.)：(.+?)〕", "\n".join(T)): caps[w, k] = CAP.get(level, 4)
        for k in DIM:
            x = first.get((w, k), {}); name = f"候選人 {w} 的「{k}」"; g = score[w, k] = grade(x.get("分數"))
            if not need(g, f"{name}沒有 1 到 4 的分數"): continue
            used.add(quoted(need, name, x, T, "候選人")); need(x.get("為什麼是這一級"), f"{name}沒寫為什麼是這一級")
            need(g <= caps.get((w, k), 4), f"{name}給了 {g} 分，但若薇在這一格給過提示，最高 {caps.get((w, k), 4)} 分")
        need(len(used) >= 4, f"候選人 {w} 的五格只用了 {len(used)} 個不同的句子；同一句撐起好幾格，先懷疑是整體印象")
    total = {w: sum(score[w, k] or 0 for k in DIM) for w in WHO}
    need(max(total.values()) - min(total.values()) >= 3, f"三個人的總分是 {total}，幾乎沒有拉開；回去讀錨點，不要都給中間")
    need(sum(len({score[w, k] for w in WHO}) > 1 for k in DIM) >= 3, "五格裡至少三格要分得出人")
    # 三、評分表
    ok = (d / "rubric.md").exists(); changed = {}
    if need(ok, "少了 rubric.md"):
        a = anchors.check(d / "rubric.md"); r.checked += a.checked; r.bad += [f"rubric.md：{b}" for b in a.bad]
        old, new = rubric(OLD), rubric(d / "rubric.md"); need(set(old) == set(new), "rubric.md 的面向要和 Ch 41 的五個一樣")
        changed = {k for k in old if old[k] != new.get(k)}; log = {(x["面向"], x["級"]): x for x in rows("三")}
        need(changed, "評分表一格都沒改；三份逐字稿裡至少有一句話，讓某個錨點有兩種讀法")
        for k in sorted(changed | set(log)):
            x = log.get(k, {}); n = f"{k[0]} {k[1]} 分"
            if not need(k in changed, f"第三段說改了{n}，rubric.md 裡卻沒有變"): continue
            if not need(x, f"rubric.md 改了{n}，第三段沒有交代"): continue
            need(plain(x.get("原本")) == plain(old.get(k)), f"{n}的「原本」和 Ch 41 的不一樣"); need(plain(x.get("改成")) == plain(new.get(k)), f"{n}的「改成」和 rubric.md 不一樣")
            cited(need, f"{n}的理由", x.get("逼我改的句子"), tapes)
    # 四、第二輪
    second = {(x["候選人"], x["面向"]): x for x in rows("四")}
    for (w, k), g in score.items():
        x = second.get((w, k), {}); name = f"第二輪，候選人 {w} 的「{k}」"; a, b, why = grade(x.get("第一輪")), grade(x.get("第二輪")), x.get("為什麼變", "")
        need(a == g, f"{name}：第一輪寫 {x.get('第一輪') or '空白'}，第二段卻是 {g}")
        if not need(b, f"{name}沒有分數"): continue
        need(b <= caps.get((w, k), 4), f"{name}給了 {b} 分，超過提示的上限 {caps.get((w, k), 4)} 分")
        if a and a != b:
            need(len(why) >= 6, f"{name}從 {a} 變成 {b}，沒有說為什麼")
            if "錨點" in why: need(any(c[0] == k for c in changed), f"{name}說是錨點改了，可是這個面向的錨點沒有動")
            if abs(a - b) >= 2 or "錨點" not in why: cited(need, name, why, tapes)
    # 五、信；六、翻轉追問
    body = sec.get("五", ""); to = re.search(r"寫給：.*?(1[345])", body); letter = plain(re.sub(r"^- 寫給：.*$", "", body, flags=re.M))
    need(to, "信沒有說寫給哪一位"); need(60 <= len(letter) <= 300, f"信的內文 {len(letter)} 字，要在 60 到 300 字之間")
    hit = re.search(BANNED, body); need(not hit, f"信裡有「{hit[0] if hit else ''}」：沒有證據、對方改不了，或提到別人")
    F = dict(re.findall(r"^- (\S+?)：(.*)$", sec.get("六", ""), re.M))
    need(F.get("換掉的事實", "").strip() in FACTS, f"「換掉的事實」要是 Ch 40 的六個之一：{'、'.join(sorted(FACTS))}")
    for k in ("追問", "原本的答案", "應該改成"): need(len(plain(F.get(k))) >= 8, f"翻轉追問的「{k}」沒填完")
    need(plain(F.get("原本的答案")) != plain(F.get("應該改成")) or not F.get("追問"), "翻轉之後答案沒有變，那就不是翻轉")
    script = Path("practice-f/script.csv").read_text(encoding="utf-8"); need(not F.get("追問") or plain(F["追問"]) not in plain(script), "這個追問是腳本裡現成的，請自己想一個")
    if all(score.values()): print("  總分，第一輪 → 第二輪：" + "；".join(f"{w}　{total[w]} → {sum(grade(second.get((w, k), {}).get('第二輪')) or 0 for k in DIM)}" for w in WHO))
    return r


def cited(need, name, text, tapes):
    """理由裡要有「14 第 36 行」這種寫法，而且那一行真的是一句發言。"""
    found = re.findall(r"(1[345]) ?第 ?(\d+) ?行", text or "")
    need(found and all(1 <= int(n) <= len(tapes[w]) and "：" in tapes[w][int(n) - 1] for w, n in found), f"{name}：要指出是哪一句，寫成「14 第 36 行」")


if __name__ == "__main__": doc.run(check)
