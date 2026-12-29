"""韌性元件。時間一律由呼叫方傳入，所以模擬器和真的服務可以共用同一份。"""
import random
from collections import deque


def backoff(attempt, base, cap=10.0, rng=random):
    """第 attempt 次重試前等多久。rng=None 代表不加抖動（大家會同時回來）。"""
    top = min(cap, base * 2 ** attempt)
    return top if rng is None else rng.random() * top      # full jitter


class RetryBudget:
    """每個正常請求存 ratio 枚代幣，每次重試花一枚。平時夠用，全面失敗時很快用完。"""

    def __init__(self, ratio=0.1, burst=10):
        self.ratio, self.burst, self.tokens, self.denied = ratio, burst, float(burst), 0

    def on_request(self, now):
        self.tokens = min(self.burst, self.tokens + self.ratio)

    def allow_retry(self, now):
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        self.denied += 1
        return False


class Breaker:
    """斷路器：最近 window 秒失敗率到 ratio 就打開；cooldown 秒後放 probes 個試探。"""

    def __init__(self, ratio=0.5, minimum=20, window=10.0, cooldown=5.0, probes=3):
        self.ratio, self.minimum, self.window = ratio, minimum, window
        self.cooldown, self.probes = cooldown, probes
        self.state, self.events, self.opened, self.trial, self.passed = "closed", deque(), 0.0, 0, 0
        self.log = []

    def _to(self, state, now):
        self.state = state
        self.log.append((round(now, 2), state))

    def allow(self, now):
        if self.state == "open":
            if now - self.opened < self.cooldown:
                return False
            self._to("half-open", now)
            self.trial = self.passed = 0
        if self.state == "half-open":
            if self.trial >= self.probes:
                return False
            self.trial += 1
        return True

    def record(self, now, ok):
        if self.state == "half-open":
            if not ok:
                self.opened = now
                return self._to("open", now)
            self.passed += 1
            if self.passed >= self.probes:
                self.events.clear()
                self._to("closed", now)
            return
        if self.state == "open":
            return                                  # 打開前送出的舊請求，不列入
        self.events.append((now, ok))
        while self.events and now - self.events[0][0] > self.window:
            self.events.popleft()
        bad = sum(not k for _, k in self.events)
        if len(self.events) >= self.minimum and bad / len(self.events) >= self.ratio:
            self.opened = now
            self._to("open", now)


class Bulkhead:
    """隔艙：同一個下游最多占用 limit 個名額，占滿就拒絕，不讓它吃光所有 worker。"""

    def __init__(self, limit):
        self.limit, self.used, self.denied = limit, 0, 0

    def acquire(self):
        if self.used >= self.limit:
            self.denied += 1
            return False
        self.used += 1
        return True

    def release(self):
        self.used -= 1
        assert self.used >= 0


class TokenBucket:
    """限流：平均每秒 rate 個，最多一次放行 burst 個。"""

    def __init__(self, rate, burst):
        self.rate, self.burst, self.tokens, self.last = rate, burst, float(burst), 0.0

    def allow(self, now):
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class AdaptiveThrottle:
    """呼叫方自我節流（SRE 書第 21 章的公式）：拒絕機率 max(0, (requests − K × accepts) / (requests + 1))。"""

    def __init__(self, k=2.0, window=120.0):
        self.k, self.window, self.events = k, window, deque()

    def probability(self, now):
        while self.events and now - self.events[0][0] > self.window:
            self.events.popleft()
        req, acc = len(self.events), sum(a for _, a in self.events)
        return max(0.0, (req - self.k * acc) / (req + 1))

    def allow(self, now, rng=random):
        if rng.random() < self.probability(now):
            self.events.append((now, False))        # 本地拒絕也算一次 request
            return False
        return True

    def record(self, now, accepted):
        self.events.append((now, accepted))
