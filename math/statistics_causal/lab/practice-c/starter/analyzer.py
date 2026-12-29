"""把這個檔案複製到 practice-c/mine/ 再改。一次呼叫最好在 20 毫秒內，檢查器會叫你幾千次。"""
import sys
from pathlib import Path

import numpy as np  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import est  # noqa: E402,F401

# 先用眼睛看 reports.py 印出來的十份簡報，寫下「簽」或「不簽」，再動手寫程式。不計分。
EYES = dict(甲="", 乙="", 丙="", 丁="", 戊="", 己="", 庚="", 辛="", 壬="", 癸="")

LEVEL = 0.95          # 你回傳的區間，自稱幾成
BLOCK_GOOD = None     # 承諾：一份乾淨、值得的報告，有多少機會被你擋下來（0～1）


def analyze(df, plan):
    """回傳 dict(verdict=…, why=[…], est=…, lo=…, hi=…)。資料壞掉、不想給數字時，後三個填 None。"""
    raise NotImplementedError
