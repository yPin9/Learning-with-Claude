"""INC-10：退款批次中途停掉，從頭再跑一次。每一次呼叫都成功，可是有人被退了兩次。

批次大小與停掉的位置是本章的假設；重複 412 筆是事故紀錄上的數字。
"""
from collections import Counter

from srelab import slo

ORDERS, STOPPED_AT = 1_830, 412


def refund_api(ledger, order):
    """付安的退款介面：照做，回 200。它不知道這是第二次。"""
    ledger.append(order)
    return 200


def main():
    ledger, codes = [], []
    todo = [f"K{n:05}" for n in range(ORDERS)]
    for o in todo[:STOPPED_AT]:                       # 第一次執行，在第 412 筆之後當掉
        codes.append(refund_api(ledger, o))
    for o in todo:                                    # 有人重跑，從第一筆開始
        codes.append(refund_api(ledger, o))
    bad = sum(c != 200 for c in codes)
    print(f"[可用性 SLI] 退款呼叫 {len(codes):,} 次，成功 {slo.sli(len(codes), bad):.1%}")
    times = Counter(ledger)
    wrong = sum(times[o] != 1 for o in todo)
    print(f"[正確性 SLI] 應退 {len(todo):,} 筆，剛好退一次的 {slo.sli(len(todo), wrong):.1%}；退了兩次的 {wrong} 筆")
    try:
        slo.sli(0, 0)
    except ValueError as e:
        print(f"[對帳那天沒有任何退款] {e}")


if __name__ == "__main__":
    main()
