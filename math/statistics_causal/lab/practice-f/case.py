"""審稿用的資料夾：三份報告的檔案、打平點、欄位。直接執行會印出每份資料的前幾列；加 --csv 資料夾 會存成 CSV。"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent)]
from stlab import est, txt  # noqa: E402,F401

import factory  # noqa: E402

REPORTS = {
    "甲": dict(file="a_ride", make=factory.ride, seed=5, line=16.0, unit="單", claim="陪跑對新外送員的單數沒有值得付錢的效果，停辦，每年省 250 萬"),
    "乙": dict(file="b_call", make=factory.call, seed=5, line=-1.25, unit="個百分點", claim="貨到付款大單出餐前先打電話確認，全部都打，每年 168 萬"),
    "丙": dict(file="c_locker", make=factory.locker, seed=5, line=10.0, unit="單", claim="辦公大樓自取櫃讓每千人每週多 15.6 單，再裝 24 區，每年 1,123 萬"),
}
FINALS = ["可簽", "有條件可簽", "退回"]
ACTIONS = ["照提案做", "縮小範圍做", "維持現狀，先補資料"]
BANDS, SLOTS = ["1,000–1,499", "1,500–2,499", "2,500 以上"], ["午餐", "晚餐", "宵夜"]
START, WEEKS = 28, 44                                       # 自取櫃在第 28 週裝好；資料是第 0～43 週


@lru_cache(None)
def _make(name, seed):
    r = REPORTS[name]
    return r["make"](r["seed"] if seed is None else seed)


def data(name, seed=None):
    """作者拿到的資料。"""
    return _make(name, seed)[0].copy()


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--csv") + 1]) if "--csv" in sys.argv else None
    for name, r in REPORTS.items():
        df = data(name)
        print(f"[{name}] {len(df):,} 列　報告 practice-f/reports/{r['file']}.md　程式 practice-f/reports/{r['file']}.py")
        print(txt.table(df.head(3).astype(str).values.tolist(), list(df.columns)))
        if out:
            out.mkdir(parents=True, exist_ok=True)
            df.to_csv(out / f"{r['file']}.csv", index=False)
            print(f"  存到 {out / (r['file'] + '.csv')}")
