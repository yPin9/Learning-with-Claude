"""你的分析。整個 starter 資料夾複製成 final/mine 再改。"""
import sys
from pathlib import Path

sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents if (p / "case.py").exists()]
from case import ACTIVE, COUPON, CUT, FIXED, MARGIN, START, est, np  # noqa: E402,F401


def analyze(d):
    """d 是 {名稱: DataFrame}，名稱見 case.py。換一份資料也要跑得動，不要把數字寫死。

    回傳 {名稱: 數字，或（估計, 下緣, 上緣）}，至少要有：
      main       主要估計，三個數字，單位照你在 plan.json 選的 target
      breakeven  同一個單位的打平點
      control、sent  主要設計用通知信的話，兩組各幾人
    其他想寫進備忘的數字，都從這裡回傳；三個一組的會變成 名稱、名稱_lo、名稱_hi。"""
    raise NotImplementedError
