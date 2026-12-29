"""開關的維運面：讀不到開關時會怎樣、哪些該清掉、組合怎麼測。"""
from datetime import date
from itertools import product

from ch02.text import pad

TODAY = date(2027, 3, 25)
# 開關: (現在, 讀不到時程式用哪個值, 用途, 負責的角色, 到期, 最近一次實際關過, 讀不到時使用者看到什麼)
FLAGS = {
    "pay_button":   (True, False, "緊急", "後端主管", None, None, "付款按鈕不見，沒有人買得到"),
    "waiting_room": (True, False, "緊急", "平台資深", None, date(2027, 2, 12), "候位室消失，所有人一起衝進來"),
    "ai_chat":      (True, False, "緊急", "平台資深", None, date(2027, 3, 19), "沒有 AI 客服，其他照常"),
    "card":         (True, True, "緊急", "後端主管", None, None, "沒有差別"),
    "atm":          (True, True, "緊急", "後端主管", None, None, "沒有差別"),
    "new_checkout": (True, False, "放量", "後端", date(2027, 1, 31), None, "退回舊的結帳，舊程式還在"),
    "xmas_banner":  (True, False, "放量", "", date(2026, 12, 31), None, "聖誕橫幅不見"),
}
HARM = {"pay_button", "waiting_room"}                               # 值變掉會直接傷到買票的人


def review():
    print("[開關服務讀不到時] 已經在跑的機器沿用記得的值；這時才啟動的機器，只能用程式裡的預設值")
    print("  " + pad("開關", 16) + pad("現在", 6) + pad("預設值", 8) + "剛啟動的機器上，使用者看到")
    for k, (now, default, *_, see) in FLAGS.items():
        print("  " + pad(k, 16) + pad("開" if now else "關", 6) + pad("開" if default else "關", 8) + see + ("　← 要改" if k in HARM and now != default else ""))


def lint():
    out = []
    for k, (now, default, use, owner, end, tried, _) in FLAGS.items():
        out += [f"{k}：讀不到時會變成相反的值，而且會傷到買票的人"] if k in HARM and now != default else []
        out += [f"{k}：沒有負責的角色"] if not owner else []
        out += [f"{k}：放量用的，{end} 就該移除，過期 {(TODAY - end).days} 天"] if end and end < TODAY else []
        out += [f"{k}：緊急用的，但從來沒有實際關過"] if use == "緊急" and tried is None else []
    print(f"[登記表檢查] {len(FLAGS)} 個開關，{len(out)} 個問題")
    for x in out:
        print("  " + x)


RULES = {
    "至少有一種付款方式": lambda f: not f["pay_button"] or f["card"] or f["atm"],
    "新的結帳還不支援轉帳，所以刷卡要開著": lambda f: not f["new_checkout"] or f["card"] or not f["pay_button"],
}


def broken(f):
    return [name for name, ok in RULES.items() if not ok(f)]


def combos():
    names, now = list(FLAGS), {k: v[0] for k, v in FLAGS.items()}
    every = [dict(zip(names, x)) for x in product((True, False), repeat=len(names))]
    bad = [f for f in every if broken(f)]
    print(f"[組合] {len(names)} 個開關有 {len(every)} 種組合，其中 {len(bad)} 種會壞；現在這一種{'會壞' if broken(now) else '沒問題'}")
    for k in names:
        f = {**now, k: not now[k]}
        if broken(f):
            print(f"  從現在只切一個就會壞：{k} 關掉 → {broken(f)[0]}")
    print(f"  只測「現在」加上「各切一個」：{len(names) + 1} 種")


if __name__ == "__main__":
    review()
    lint()
    combos()
