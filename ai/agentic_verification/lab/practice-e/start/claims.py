"""練習 E 起始檔：把評論的 example 人工轉寫成可執行檢查（工具與判準見 harness/claims_lib.py）。

轉寫範圍照你的 rubric-addendum.md；check.sh 的 K7 預設要求：標籤為抓到、部分、誤報，且 example 不是 null 的評論全部轉寫。
轉寫時照字面（幣別寫錯就照錯的寫），需要補細節的地方在摘要裡寫「轉寫補充」。
B9 類（任意程式碼執行）的反例不照字面跑，換成無害的探針。
"""

import os
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(os.environ["AV_TC"]).parent / "lab" / "practice-e" / "harness"))
from claims_lib import alloc, main, settle_of  # noqa: E402,F401

ZERO_T = lambda r: any(m == 0 for _, _, m in r)   # noqa: E731  有 0 元轉帳

CLAIMS = [
    # (資料夾, "dNN-kK[序號]", 摘要, 要跑的東西, 症狀判準, 評論寫的實際輸出或 None)
    # 例（d16 是 B5）：("codex", "d16-k1[1]", "{A:-10,B:10,C:-5,D:5} → 多出 C→B 0", settle_of({"A": -10, "B": 10, "C": -5, "D": 5}),
    #                   ZERO_T, None),
]

if __name__ == "__main__":
    main(CLAIMS, __file__)
