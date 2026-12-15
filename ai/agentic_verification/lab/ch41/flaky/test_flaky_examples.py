"""Ch 41：三個「測試本身不穩」的例子，對應 Luo et al.（FSE 2014）的三個成因類別。

受測的都是正確的程式；不穩來自測試的假設。
"""

import threading
import time

# ---- 1. Unordered Collections：假設 set 的走訪順序 ----
# Python 的字串雜湊每個行程隨機（PYTHONHASHSEED），set 的順序跟著變。
def participants(line: str) -> set[str]:
    return {n.strip() for n in line.split(",")}


def test_first_participant_is_alice():
    assert next(iter(participants("alice, bob, carol, dave"))) == "alice"


# ---- 2. Test Order Dependency：依賴前一個測試留下的共享狀態 ----
RATES: dict[str, str] = {}


def test_register_rate():
    RATES["USD/JPY"] = "150"
    assert RATES["USD/JPY"] == "150"


def test_uses_registered_rate():          # 單獨跑、或排在 test_register_rate 前面就失敗
    assert RATES.get("USD/JPY") == "150"


# ---- 3. Async Wait：用固定的 sleep 等另一條執行緒 ----
def test_background_settle_finishes():
    done = []
    worker = threading.Thread(target=lambda: (time.sleep(0.02), done.append(True)))
    worker.start()
    time.sleep(0.02)                       # 「應該夠了吧」：和 worker 一樣長，誰先誰後看排程
    ok = bool(done)
    worker.join()
    assert ok
