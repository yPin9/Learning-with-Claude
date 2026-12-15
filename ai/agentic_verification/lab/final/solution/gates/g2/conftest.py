"""第 2 關的 Hypothesis 設定（沿用練習 C given/tests/conftest.py，逐字相同的三個 profile）。

profile 由環境變數 HYPOTHESIS_PROFILE 選；沒設時，有設 CI 就用 Hypothesis 內建的 ci，否則用 dev。
  dev       平常開發：每次隨機 seed（可用 --hypothesis-seed=N 固定）、不寫反例資料庫、不設 deadline
  ci        Hypothesis 內建（Ch 15）：derandomize=True，每次同一批輸入；database=None；deadline=None
  mutation  mutmut 用：derandomize（每個 mutant 吃同一批輸入，分數才能重現）、每個 property 50 個例子
"""

import os

from hypothesis import settings

settings.register_profile("dev", database=None, deadline=None)
settings.register_profile("mutation", database=None, deadline=None, derandomize=True, max_examples=50)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE") or ("ci" if os.environ.get("CI") else "dev"))
