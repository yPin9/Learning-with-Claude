# Ch 16 的 Hypothesis 設定：不寫反例資料庫（不在工作目錄留下 .hypothesis/）、關掉 deadline 避免慢機器誤判。
#   ch16（預設）：derandomize=True，每次產生的輸入都一樣，輸出可以逐字重現。
#   ch16-rate   ：不 derandomize，配合 --hypothesis-seed=N 量「換 seed 之後還抓不抓得到」（rate.py 用）。
import os

from hypothesis import settings

settings.register_profile("ch16", database=None, derandomize=True, deadline=None, max_examples=300)
settings.register_profile("ch16-rate", database=None, deadline=None, max_examples=300)
settings.load_profile(os.environ.get("CH16_PROFILE", "ch16"))
