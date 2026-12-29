"""對質：六個數字放在同一把尺上，換算的每一步，以及「取平均」會發生什麼事。會用到示範解答。"""
from case import DESIGNS, MARGIN, SHIP, txt
from check import FEEDS, PER, PEOPLE, averages, load, side

S = load("practice-e/solution")
got = {k: getattr(S, k)(*FEEDS[k]()) for k in DESIGNS}
rows = []
for k, name in DESIGNS.items():
    t, e = S.TABLE[k], got[k]
    cash = [t["fee"] - SHIP * t["orders"] + MARGIN * v for v in e]
    rows.append([name, t["who"], f"{e[0]:.2f}", f"{e[1]:.2f}～{e[2]:.2f}", f"{t['orders']:.2f}", f"{t['breakeven']:.2f}", side(e, t["breakeven"]), f"{cash[0]:+.0f}（{cash[1]:+.0f}～{cash[2]:+.0f}）"])
print("[對質表] 單位都是每人每四週")
print(txt.table(rows, ["設計", "估的是誰", "多幾單", "95% 區間", "有卡時幾單", "打平點", "在打平點的", "NT$"]))
print("[離自己的打平點多遠] 估計 − 打平點，右邊是賺")
print(txt.forest([(name, *(v - S.TABLE[k]["breakeven"] for v in got[k])) for k, name in DESIGNS.items()]))

raw, p = got["rollout"][0] / PER, PEOPLE.card.mean()
print("[分批上線怎麼換算]")
print(f"  每千位活躍使用者、每週            {raw:.1f} 單")
print(f"  每位活躍使用者、每四週  ×4÷1000   {raw * 4 / 1000:.4f} 單")
print(f"  每位持卡人、每四週  ÷{p:.4f}      {got['rollout'][0]:.2f} 單")
print("[當時的平均持卡率如果不是 12.4%]")
print(txt.table([[f"{100 * q:.1f}%", f"{raw * 4 / 1000 / q:.2f}", "超過打平點" if q < 0.0695 else "剛好打平" if q < 0.0705 else "不到打平點"] for q in (p, .10, .08, .07, .06, .05)],
                ["持卡率", "每位持卡人多幾單", ""]))

keep = {k: v for k, v in got.items() if k != "late"}
m = averages({k: v[0] for k, v in keep.items()}, {k: (v[2] - v[1]) / 3.92 for k, v in keep.items()})
print("[取平均] 每一種都有人在會議上提過")
for label, key in (("五個數字直接平均", "直接相減、調整或配對、邀請信、點數門檻、分批上線的平均"), ("五個數字照精確度加權", "直接相減、調整或配對、邀請信、點數門檻、分批上線照精確度加權的平均"),
                   ("去掉直接相減再平均", "調整或配對、邀請信、點數門檻、分批上線的平均"), ("兩個都估持卡人的平均", "調整或配對、分批上線的平均")):
    print(f"  {txt.pad(label, 22)} {m[key]:.2f}")
