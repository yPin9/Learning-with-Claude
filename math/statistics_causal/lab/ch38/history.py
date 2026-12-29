"""拿過去兩週的真實紀錄當材料：重新分組就是一次 A/A；在新版那組加上已知的效果，就是一次「注入測試」。"""
import numpy as np
from xp import assign, world

COLS = ["user", "day", "sessions", "orders", "sessions_pre", "orders_pre"]


def people(n=5_000, seed=38):
    df, _ = world.checkout_ab(n=n, effect=0, seed=seed)  # effect=0：這兩週沒有任何實驗
    return {k: df[k].to_numpy() for k in COLS}


def trial(base, key, g, q=0.0, resend=0.08, lost=0.0, noise=0.02):
    """一次假實驗：回傳（原始紀錄, 伺服器端的分派名單）。q：新版讓每次失敗的結帳有 q 的機會救回來。
    resend：每次造訪有這個機會重送一列紀錄。noise：不分組別，每個人有這個機會整筆沒收到。
    lost：新版的零單使用者另外有這個比例沒留下紀錄。"""
    rows = dict(base, arm=assign(key, base["user"]))
    b = rows["arm"] == 1
    saved = g.binomial(rows["sessions"] - rows["orders"], q) * b
    rows["orders"] = rows["orders"] + saved
    keep = ~(b & (rows["orders"] == 0) & (g.random(len(b)) < lost)) & (g.random(len(b)) >= noise)
    times = (1 + g.binomial(rows["sessions"], resend)) * keep
    idx = np.repeat(np.arange(len(b)), times)
    return {k: v[idx] for k, v in rows.items()}, dict(user=base["user"], arm=rows["arm"])


def injected(base, q):
    """注入的效果換算成各指標的單位：每次失敗有 q 的機會救回來。"""
    fail = (base["sessions"] - base["orders"]).mean()
    return {"每人單數": q * fail, "結帳成功率": 100 * q * fail / base["sessions"].mean()}
