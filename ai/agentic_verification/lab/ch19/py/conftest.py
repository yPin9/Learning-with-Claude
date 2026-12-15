# 和 Ch 16 一樣：不寫反例資料庫（不在 repo 留 .hypothesis/）、關掉 deadline。
# derandomize 不在這裡開：run.sh 用 --hypothesis-seed 固定。
from hypothesis import settings

settings.register_profile("ch19", database=None, deadline=None)
settings.load_profile("ch19")
