"""隱藏測試的 Hypothesis 設定：每次評分吃同一批輸入（derandomize），k 次 trial 的分數才能互相比較。
測試本體與 ref_ledger.py 是 solution/gates/g2/ 的逐字複本（run.sh 用 cmp 確認）。"""

from hypothesis import settings

settings.register_profile("hidden", database=None, deadline=None, derandomize=True)
settings.load_profile("hidden")
