"""你的答案。整個 starter 資料夾複製成 practice-e/mine 再改。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import FEE, MARGIN, SHIP, chapter, est, np  # noqa: E402,F401

# ── 一、五種設計。每個函式回傳（估計, 下緣, 上緣），單位一律是「每位拿到卡的人、每四週、多幾單」──────────
TARGET = dict(adjust=None,    # "持卡人" 或 "所有使用者"：你的調整法估的是誰
              rollout=None)   # "全部" 或 "第一批前 12 週"：你的加總方式在估哪一段


def naive(people):
    raise NotImplementedError


def adjust(people):
    raise NotImplementedError


def invite(letters):
    raise NotImplementedError


def points(gift):
    raise NotImplementedError


def rollout(panel, people):
    raise NotImplementedError


def late(panel, people):
    """同一份面板，只看第三批（start＝40）上線之後。"""
    raise NotImplementedError


# ── 二、對質表 ───────────────────────────────────────────────────────────────
# who：從 case.WHO 選。orders：這群人有卡時每四週幾單。fee：公司向這群人收多少月費。
# breakeven：這群人的打平點。assume：要相信什麼（自己的話）。
# fails：哪一件事發生的話，數字本身就錯了；從 case.FAILS 選一個最擔心的。
_blank = dict(who=None, orders=None, fee=None, breakeven=None, assume="", fails=None)
TABLE = {k: dict(_blank) for k in ("naive", "adjust", "invite", "points", "rollout", "late")}

# 要多嚴重，「有沒有超過打平點」的結論就會翻過來
FLIPS = dict(adjust=None,     # 漏掉的變數要各解釋掉辦卡與單數剩餘變異的幾成（Ch 37 的穩健值，寫小數）
             invite=None,     # 信本身要讓每位收信的人多幾單
             rollout=None)    # 上線那段期間的平均持卡率要低到多少（寫小數）

# ── 三、五個決定 ─────────────────────────────────────────────────────────────
# design：用哪一列。effect：你拿來做決定的那個數字。verdict：做／不做／先試。why：一句理由。
# 視情況再加：payback（一次付清的錢要幾個四週才回本）、people（預計拉進幾位）、
#             price（明知不划算還是要做：每人每四週賺賠多少元）、test（先試什麼、看什麼、多少算過）
CHOICES = {k: dict(design=None, effect=None, verdict=None, why="") for k in ("加碼", "寄信", "門檻", "新區", "上限")}

# 執行長：「給我一個數字就好。」你要給就填數字，不給就留 None；兩種都要寫回覆。
ONE_NUMBER = None
ONE_REPLY = ""

# 備忘裡如果用到上面沒有的數字，在這裡登記來源，例如 {"每四週的免運上限（雅雯的提案）": 5}
NUMBERS = {}
