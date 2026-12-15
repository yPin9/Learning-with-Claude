# Ch 41：nightly 用的 Hypothesis profile。GitHub Actions 同時設了 CI=true 與 GITHUB_ACTIONS=true，
# Hypothesis 6.170 看到任一個就自動載入 ci profile（derandomize=True，--hypothesis-seed 不再生效）。
# 只拿掉 CI 不夠；nightly 要用 --hypothesis-profile=nightly 明確關掉 derandomize。
from hypothesis import settings

settings.register_profile("nightly", derandomize=False, database=None, deadline=None)
