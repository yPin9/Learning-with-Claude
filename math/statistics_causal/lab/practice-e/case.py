"""練習 E 的案卷：四份資料、五個決定、可以填的詞。直接執行會印出資料長什麼樣子。"""
import importlib.util
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
from stlab import est, txt, world  # noqa: E402,F401

FEE, SHIP, MARGIN, ACTIVE = world.CARD_FEE, world.SHIP_FEE, world.MARGIN, 600_000
BUDGET = 12_000_000                                    # 加碼的一次性預算
COUPON = 128                                           # 首月 NT$1：少收 129 − 1

WHO = ["兩群不同的人", "持卡人", "所有使用者", "收到信才辦的人", "剛滿門檻的人", "第三批的持卡人"]
FAILS = {
    "甲": "有一種人本來就點得多，又比較會辦卡，而資料沒有那一欄",
    "乙": "信本身就讓沒辦卡的人也多點了單",
    "丙": "差幾點的人湊單衝過門檻",
    "丁": "先開的區本來就成長得比較快",
    "戊": "上線那段期間的持卡率，比現在低很多",
    "己": "收到信的人有七成沒有辦卡",
    "庚": "門檻附近的人和一般持卡人不一樣",
    "辛": "同一區前後幾週的單數會互相牽連",
}
DESIGNS = dict(naive="直接相減", adjust="調整或配對", invite="邀請信", points="點數門檻", rollout="分批上線", late="只看第三批")
CASES = dict(加碼="花 1,200 萬行銷預算，找更多像現在持卡人的人（柏翰）", 寄信="對沒收過信的人再寄一輪「首月 NT$1」（成長團隊）",
             門檻="送卡的點數門檻從 300 降到 250（會員團隊）", 新區="明年進 8 個新區，條件像當初最後才開的那幾區，要不要一開區就賣卡（執行長）",
             上限="免運改成每四週最多 5 單（雅雯）")
VERDICTS = ["做", "不做", "先試"]


@lru_cache(None)
def data(name, seed=None, **kw):
    """name：people、letters、gift、panel。回傳 (資料, 封著的答案)。"""
    make = dict(people=world.card_observational, letters=world.card_invite, gift=world.points_gift, panel=world.rollout)[name]
    return make(**({} if seed is None else dict(seed=seed)), **kw)


def chapter(n):
    """借用某一章的 common.py，例如 chapter(32).cs。"""
    name = f"ch{n}_common"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, LAB / f"ch{n}" / "common.py")
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


if __name__ == "__main__":
    for name, what, cols in (("people", "全部開辦之後，活躍使用者的一成隨機樣本；誰想辦卡誰就辦", ["region", "tenure", "dist", "office", "orders_pre", "card", "orders"]),
                             ("letters", "另外六萬人，擲銅板決定寄不寄「首月 NT$1」的信", ["orders_pre", "invited", "card", "orders"]),
                             ("gift", "另外四萬人，點數滿 300 自動送一個月的卡，不收月費", ["orders_pre", "points", "card", "orders"]),
                             ("panel", "40 區 × 60 週；y＝每千位活躍使用者（有沒有卡都算）每週幾單", ["region", "week", "cohort", "start", "on", "y"])):
        df = data(name)[0]
        print(f"[{name}] {len(df):,} 列。{what}")
        print(txt.table(df[cols].head(3).astype(str).values.tolist(), cols))
