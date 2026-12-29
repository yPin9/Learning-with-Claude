"""讀帶時間的逐字稿，列出時間花在哪、第一個數字何時出現、代價和失敗是自己說的還是被問出來的。
〔標記〕是人標的，程式只負責數。它不知道一句話說得對不對。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch39.clock import plan
from sdlab.stats import table


def load(path):
    """回傳 (段落 [(名稱, 開始分)], 發言 [(開始分, 誰, 標記)], 結束分)。"""
    text = Path(path).read_text(encoding="utf-8"); mins = lambda m, s: int(m) + int(s) / 60
    parts = [(n, mins(m, s)) for n, m, s in re.findall(r"^== (\S+) \[(\d+):(\d+)\]", text, re.M)]
    turns = [(mins(m, s), who, re.findall(r"〔(.+?)〕", line)) for m, s, who, line in re.findall(r"^\[(\d+):(\d+)\] (\S+?)：(.*)$", text, re.M)]
    end = re.search(r"^\[(\d+):(\d+)\] 結束", text, re.M)
    if not parts or not turns or not end: raise ValueError(f"{path}：缺段落、發言或結束時間，沒有東西可以算")
    at = [t for t, _, _ in turns]
    if at != sorted(at): raise ValueError(f"{path}：時間倒退")
    return parts, turns, mins(*end.groups())


def spent(parts, end):
    out = {}
    for (n, s), (_, e) in zip(parts, parts[1:] + [("", end)]): out[n] = out.get(n, 0) + e - s
    return out


def signals(turns, end, me="你"):
    first = lambda tag: next((f"第 {t:.0f} 分" for t, w, g in turns if w == me and tag in g), "沒有")
    own, asked, run, longest = {"代價": 0, "失敗": 0}, {"代價": 0, "失敗": 0}, None, 0
    prompt = False
    for t, w, g in turns + [(end, "", [])]:
        if w == me: run = t if run is None else run
        elif run is not None: longest = max(longest, t - run); run = None
        if w == me:
            for k in own: (asked if prompt else own)[k] += g.count(k)
            prompt = False
        else: prompt = "追問" in g
    return [("第一個數字", first("量級")), ("一筆資料第一次走完", first("走完")), ("自己說出的代價", own["代價"]), ("被問才說的代價", asked["代價"]),
            ("自己說出的失敗", own["失敗"]), ("被問才說的失敗", asked["失敗"]), ("連續講最久", f"{longest:.1f} 分"), ("當場改掉自己的決定", sum(g.count("修正") for _, w, g in turns if w == me))]


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：uv run python -m ch39.tape 逐字稿.md …")
    T = [load(p) for p in sys.argv[1:]]; S = [spent(p, e) for p, _, e in T]; head = [Path(p).stem for p in sys.argv[1:]]
    print("[時間花在哪，分鐘]"); table([(n, f"{e - s:.0f}", *(f"{x.get(n, 0):.0f}" for x in S)) for n, s, e, *_ in plan()], ["段落", "建議", *head], right=range(1, 2 + len(T)))
    print("[聽的人記得下什麼]"); G = [signals(t, e) for _, t, e in T]
    table([(k, *(str(g[i][1]) for g in G)) for i, (k, _) in enumerate(G[0])], ["", *head], right=range(1, 1 + len(T)))
