"""把 story map 畫成 ASCII，並檢查每一版是不是一段走得完的路。
用法：uv run python ch22/storymap.py [--cut release|layer|step] [--without S13] [--quiet]"""
import argparse
import csv
import sys

PEOPLE = {"both": ["自己訂的人", "替別人訂的人"], "proxy": ["替別人訂的人"]}
read = lambda f: list(csv.DictReader(open(f"ch22/{f}.csv", encoding="utf-8")))
wide = lambda s: sum(2 if ord(c) > 0x2E7F else 1 for c in s)
pad = lambda s, n: s + " " * max(0, n - wide(s))

ap = argparse.ArgumentParser()
ap.add_argument("--cut", default="release", choices=["release", "layer", "step"])
ap.add_argument("--without", default="")
ap.add_argument("--quiet", action="store_true")
opt = ap.parse_args()

bone, stories = read("backbone"), [s for s in read("stories") if s["id"] not in opt.without.split(",")]
steps = [b["step"] for b in bone]


def plan(s):  # 每張 story 的畫面與後端各在哪一版做：回傳 (畫面版次, 後端版次)
    k = steps.index(s["step"])
    if s["release"] == "以後": return None
    if opt.cut == "layer": return (2 if k < 3 else 3), 1       # 後端先全部做完，再分兩批做畫面
    if opt.cut == "step": return (1 + k // 3 if k < 6 else 3,) * 2  # 從流程的前段開始，一段一段做到好
    return (int(s["release"]),) * 2


def draw():
    W = 12
    line = "+" + ("-" * W + "+") * len(steps)
    row = lambda cells: print("|" + "|".join(pad(c, W) for c in cells) + "|")
    print(line); row([" " + s for s in steps]); print(line.replace("-", "="))
    for r in ("1", "2", "3", "以後"):
        cols = [[f"{s['id']} {s['short']}" for s in stories if s["step"] == st and s["release"] == r] for st in steps]
        for i in range(max(map(len, cols))): row([c[i] if i < len(c) else "" for c in cols])
        d = sum(int(s["ui"]) + int(s["api"]) for s in stories if s["release"] == r)
        tag = f" {'第 ' + r + ' 版' if r != '以後' else r}：{d} 人日 "
        print("+" + tag + "-" * (len(line) - 2 - wide(tag)) + "+")


def check():
    bad = days = 0
    first = None
    for r in (1, 2, 3):
        now = [(s, *plan(s)) for s in stories if plan(s)]
        ui = sum(int(s["ui"]) for s, u, a in now if u == r)
        api = sum(int(s["api"]) for s, u, a in now if a == r)
        days += ui + api
        msg = []
        if api and not ui: msg.append("只做後端：這一版上線，使用者看不到任何改變")
        half = [s["id"] for s, u, a in now if int(s["api"]) and int(s["ui"]) and a == r and u > r]
        if half: msg.append(f"後端先做、畫面還沒有：{'、'.join(half)}")
        cut = {}
        for p in PEOPLE["both"]:
            for b in bone:
                if p not in PEOPLE[b["who"]] or b["walks_today"] == "1": continue
                if not any(s["step"] == b["step"] and p in PEOPLE[s["who"]] and int(s["ui"]) and u <= r for s, u, a in now):
                    cut.setdefault(p, []).append(b["step"])
        for p, st in cut.items(): msg.append(f"{p}斷在：{'、'.join(st)}")
        if not cut and first is None: first = days
        bad += len(msg)
        print(f"第 {r} 版（畫面 {ui}＋後端 {api}，累計 {days} 人日）{'：走得完' if not msg else ''}")
        for m in msg: print(f"  ✗ {m}")
    print(f"第一次兩種人都走得完：{f'第 {first} 人日' if first else '三版做完都沒有'}")
    return bad


if not opt.quiet: draw()
sys.exit(1 if check() else 0)
