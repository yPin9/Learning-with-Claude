"""練習 C 的主持人：依時間給事件，問你要看什麼、做什麼，並算出隊伍的變化。

uv run python practice-c/play.py 我的資料夾            開始演練，決定存進 我的資料夾/decisions.csv
uv run python practice-c/play.py 我的資料夾 --replay   照存好的決定重播一次，不提問
uv run python practice-c/play.py --compare             （演練完再看）幾種做法的結果
"""
import csv
import sys
from pathlib import Path
from unicodedata import east_asian_width

LOOK = {"圖": "閘口的圖", "名單": "每台平板的離線名單", "變更": "今天的變更", "場館": "場館的人與網路"}
DO = {
    "宣告": "宣告事故，指定指揮",
    "加機器": "閘口服務加到兩倍（約 10 分鐘生效）",
    "重啟": "重啟閘口服務（約 2 分鐘不能連線驗票）",
    "關開關": "關掉今天打開的開關",
    "北離線": "北門平板改離線驗票",
    "南離線": "南門平板改離線驗票",
    "南熱點": "用手機熱點替南門平板更新名單（約 8 分鐘）",
    "南人工": "南門改紙本名單人工核對",
    "分流": "請場館把南門一半的人帶去北門",
    "問延後": "把現況交給主辦單位，由對方決定要不要延後開演",
}
TIMES = ("18:32", "18:37", "18:42", "18:48", "18:55", "19:05", "19:20")
DOORS, END, ROAD = "19:30", "20:15", 500            # 南門超過 500 人就會排到馬路
EVENTS = {
    "18:32": ["宗翰：北門的工作人員說，掃票要轉五、六秒。人還不多。"],
    "18:37": ["雅筑：社群上有人說南門「刷不過」，已經有三則。", "宗翰：南門也打來了，有幾台平板顯示沒有網路。"],
    "18:42": ["告警：入場驗票，1 秒內成功的比例低於 90%，已經 5 分鐘。",
              "佩珊：去年跨年也是這樣，那次是機器不夠。要不要先加機器？"],
    "18:48": ["宗翰：主辦單位問幾點會好，臉色不太好看。", "冠宇：平板可以切離線。要全部切嗎？"],
    "18:55": ["品妍：有記者在現場拍排隊的人。我們要不要說點什麼？"],
    "19:05": ["詠晴：我看到 18:10 有人打開「即時重複票檢查」的開關，每掃一張都去查訂單資料庫。時間對得上。"],
    "19:20": ["宗翰：再十分鐘開演。主辦單位要我現在給一個說法。"],
}
TRUTH = """[揭曉] 兩件互不相干的事，剛好同一個晚上
  一、18:10 打開的「即時重複票檢查」讓每次掃描多等五秒，兩個門都慢。加機器沒有用，慢的是訂單資料庫那一段。
  二、南門的無線網路太擠。10 台平板裡 7 台從 17:10 起就沒有更新過離線名單，之後轉讓、購買的票都不在上面。
  題目沒有告訴你的：開關是誰、為什麼在開演日打開的。檢討裡寫「還不知道」。"""


def events(t, n):
    """大部分事件和你的決定無關；已經處理過的，換一句話。"""
    said = list(EVENTS[t])
    if t == "18:48" and "離線" in n.mode.values():
        said[1] = "冠宇：已經切離線的門動得比較快了。" + ("" if n.mode["南"] == "離線" else "南門要不要也切？")
    if t == "19:05" and not n.switch:
        said = ["詠晴：開關關掉之後，資料庫那邊恢復正常了。"]
    return said


def pad(s, n):
    return str(s) + " " * max(0, n - sum(2 if east_asian_width(c) in "WF" else 1 for c in str(s)))


def mins(t):
    return int(t[:2]) * 60 + int(t[3:5])


def clock(m):
    return f"{m // 60:02}:{m % 60:02}"


class Night:
    """跨年場的兩個門。人數與速度是題目設定的，不是量來的。"""

    def __init__(self):
        self.t, self.wait = mins("18:30"), {"北": 120.0, "南": 80.0}
        self.mode, self.switch, self.fresh = {"北": "連線", "南": "連線"}, True, None
        self.down, self.split, self.wrong, self.history = None, False, 0.0, {}

    def act(self, what):
        if what == "關開關":
            self.switch = False
        elif what == "重啟":
            self.down = self.t + 2
        elif what in ("北離線", "南離線"):
            self.mode[what[0]] = "離線"
        elif what == "南人工":
            self.mode["南"] = "人工"
        elif what == "南熱點":
            self.fresh = self.fresh or self.t + 8
        elif what == "分流":
            self.split = True

    def synced(self):
        return self.fresh is not None and self.t >= self.fresh

    def speed(self, gate):
        """(每分鐘進場幾人, 其中被誤擋的比例)"""
        n, mode = {"北": 14, "南": 10}[gate], self.mode[gate]
        if mode == "人工":
            return 28, 0
        if mode == "離線":
            stale = gate == "南" and not self.synced()
            return (50, .7 * .05) if stale else (n * 6, 0)
        if self.down and self.t < self.down:
            return 0, 0
        works = n if gate == "北" or self.synced() else n / 2
        return works * (2.5 if self.switch else 6), 0

    def step(self):
        late = self.t >= mins("19:20")
        come = {"北": 55, "南": 45} if not late else {"北": 27, "南": 22}
        if self.t >= mins(DOORS):
            come = {"北": 0, "南": 0}
        if self.split:
            move = come["南"] / 2 + min(20, self.wait["南"] / 2)
            come["北"] += move
            come["南"] -= move
        for g in self.wait:
            fast, bad = self.speed(g)
            self.wait[g] = max(0, self.wait[g] + come[g])
            went = min(self.wait[g], fast)
            self.wait[g] -= went
            self.wrong += went * bad
        self.t += 1
        self.history[clock(self.t)] = self.outside()

    def until(self, t):
        while self.t < mins(t):
            self.step()

    def outside(self):
        return round(sum(self.wait.values()))

    def look(self, what):
        slow = [g for g in "北南" if self.mode[g] == "連線" and (self.switch or (g == "南" and not self.synced()))]
        return {
            "圖": f"還在用連線驗票而且慢的門：{'、'.join(slow) or '沒有'}。閘口服務 CPU 22%，{'在等訂單資料庫回應' if self.switch else '回應正常'}。",
            "名單": "北門 14 台都在 10 分鐘內更新過；南門 " + ("10 台都更新完了。" if self.synced()
                    else "只有 3 台，其他 7 台停在 17:10。" + ("熱點正在更新。" if self.fresh else "")),
            "變更": "18:10 打開「即時重複票檢查」（閘口、開關、沒有審查）。" + ("" if self.switch else "已經關掉了。"),
            "場館": f"南門外 {self.wait['南']:.0f} 人、北門外 {self.wait['北']:.0f} 人。南門的無線網路很擠，手機熱點可以用。",
        }[what]


def status(n):
    line = f"  門外　北 {n.wait['北']:5,.0f} 人　南 {n.wait['南']:5,.0f} 人"
    if n.wrong >= 1:
        line += f"　　有票卻被擋下 {n.wrong:.0f} 人"
    if n.wait["南"] > ROAD:
        line += "\n  場館：南門的隊伍快排到馬路上了，需要有人決定怎麼辦"
    return line


def result(n):
    """演完之後的四個數字。檢討要用。"""
    n.until(DOORS)
    outside = n.outside()
    n.until(END)
    peak = max(n.history.values())
    clear = next((t for t, v in n.history.items() if mins(t) > mins("18:45") and all(
        x < 100 for u, x in n.history.items() if mins(u) >= mins(t))), None)
    return {"開演時還在外面": outside, "有票卻被擋下": round(n.wrong), "門外最多": peak, "隊伍消化完": clear or "20:15 還沒有"}


def play(rows):
    """rows：{時刻: (看, 做)}。回傳 (Night, 結果)。給檢查器與 --compare 用，不印東西。"""
    n = Night()
    n.road = []
    for t in TIMES:
        n.until(t)
        n.road += [t] if n.wait["南"] > ROAD else []
        for what in rows.get(t, ((), ()))[1]:
            n.act(what)
    return n, result(n)


def load(path, partial=False):
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            see, do = r["look"].split(), r["do"].split()
            if r["time"] not in TIMES or r["time"] in out or set(see) - set(LOOK) or set(do) - set(DO):
                raise ValueError(f"decisions.csv 看不懂：{r['time']} {r['look']} {r['do']}")
            out[r["time"]] = (see, do, r["why"].strip())
    if set(out) != set(TIMES) and not partial:
        raise ValueError("decisions.csv 沒有演完：少了 " + "、".join(t for t in TIMES if t not in out))
    return out


def ask(prompt, menu, most):
    while True:
        got = input(prompt).split()
        if set(got) <= set(menu) and len(got) <= most:
            return got
        print(f"    只能填：{' '.join(menu)}（最多 {most} 個，用空格分開）")


def save(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time", "look", "do", "why"])
        w.writerows([t, " ".join(a), " ".join(b), c] for t, (a, b, c) in rows.items())


def show(folder, done):
    """done：已經有決定的時刻。--replay 給全部；中途離開過的，給前面幾個，從沒做完的地方接著問。"""
    n, rows, half = Night(), {}, folder / "decisions.partial.csv"
    whole = len(done) == len(TIMES)
    print("跨年場。18:00 開門，19:30 開演，還有約 5,700 人要進場。北門 14 台平板，南門 10 台。現在你在線上。")
    if not whole:
        print("看：" + "　".join(f"{k}＝{v}" for k, v in LOOK.items()))
        print("做：" + "\n　　".join(f"{k}＝{v}" for k, v in DO.items()))
    for t in TIMES:
        n.until(t)
        print(f"\n── {t} " + "─" * 40 + f"\n{status(n)}")
        print("\n".join("  " + e for e in events(t, n)))
        saved = done.get(t)
        see = saved[0] if saved else ask("  要看什麼（最多兩樣，Enter 跳過）？", LOOK, 2)
        for what in see:
            print(f"    看{what}：{n.look(what)}")
        do = saved[1] if saved else ask("  決定做什麼（最多三樣，Enter 跳過）？", DO, 3)
        why = saved[2] if saved else input("  一句話：為什麼？交給誰？幾點前回報？")
        if saved:
            print(f"  → {' '.join(do) or '（沒有動作）'}　{why}")
        for what in do:
            n.act(what)
        rows[t] = (see, do, why)
        if not whole:
            save(half, rows)
    if not whole:
        half.replace(folder / "decisions.csv")
    print("\n[結果] 寫檢討時要用")
    for k, v in result(n).items():
        print(f"  {k}　{v}")
    print(TRUTH)


PLANS = {
    "什麼都不做": {},
    "18:42 加機器": {"18:42": "加機器"},
    "18:42 重啟閘口服務": {"18:42": "重啟"},
    "18:48 兩個門都切離線": {"18:48": "北離線 南離線"},
    "19:05 才關開關": {"19:05": "關開關"},
    "18:42 北門離線、南門先更新再離線": {"18:42": "北離線 南熱點", "18:55": "南離線"},
    "18:42 關開關並更新南門、再離線": {"18:42": "關開關 南熱點", "18:55": "南離線"},
}


def compare():
    print(pad("做法", 38) + "開演時還在外面　有票卻被擋下　隊伍消化完")
    for name, plan in PLANS.items():
        _, r = play({t: ((), v.split()) for t, v in plan.items()})
        print(pad(name, 38) + f"{r['開演時還在外面']:9,} 人　{r['有票卻被擋下']:7} 人　　{r['隊伍消化完']}")


def main(argv):
    if argv == ["--compare"]:
        compare()
        return 0
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    folder = Path(argv[0])
    try:
        if "--replay" in argv:
            show(folder, load(folder / "decisions.csv"))
            return 0
        if not folder.is_dir():
            print(f"沒有這個資料夾：{folder}。先複製 practice-c/blank")
            return 2
        if (folder / "decisions.csv").exists():
            print("這個資料夾已經演過一次。要重玩請另外複製一份，第一次的決定留著對照")
            return 2
        half = folder / "decisions.partial.csv"
        show(folder, load(half, partial=True) if half.exists() else {})
    except (OSError, ValueError, KeyError, AttributeError) as e:
        print(f"讀不到或看不懂：{e}")
        return 2
    except (EOFError, KeyboardInterrupt):
        print("\n中途離開。已經答完的時刻有存下來，再跑一次會從下一個時刻接著問")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
