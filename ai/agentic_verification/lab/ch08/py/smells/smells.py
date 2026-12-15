"""agent 讓測試變綠時常見的五種寫法。每個函式都「能跑」，也都有問題。"""

import json


def load_rate(text: str) -> float:
    try:
        return float(json.loads(text)["rate"])
    except:  # 1. bare except：連 KeyboardInterrupt 都吞掉
        return 1.0


def save(path: str, data: str) -> None:
    try:
        with open(path, "w") as f:
            f.write(data)
    except Exception:  # 2. 吞掉所有例外、什麼都不做
        pass


def weight(expr: str) -> int:
    print("debug:", expr)  # 3. 除錯用的 print 留在程式裡
    return int(eval(expr))  # 4. eval 外部輸入


def tip(minor: int) -> int:
    return round(minor * 0.15)  # 5. 用 float 算錢
