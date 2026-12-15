"""Ch 24 §1：Z3 的三種回答（sat / unsat / unknown）與「證明 = 否定式 unsat」。"""

from z3 import And, Int, Ints, IntVal, Not, Solver, simplify, sat

x, y = Ints("x y")

print("-- 1. 找一組解：x + y == 10, x > y, y > 0")
s = Solver()
s.add(x + y == 10, x > y, y > 0)
print(s.check(), s.model())

print("-- 2. 再加 x < 5：沒有任何整數解")
s.add(x < 5)
print(s.check())

print("-- 3. 證明：對所有整數 a 與正整數 d，a == d*(a div d) + (a mod d) 且 0 <= mod < d")
a, d = Int("a"), Int("d")
claim = And(a == d * (a / d) + a % d, 0 <= a % d, a % d < d)
s = Solver()
s.add(d > 0, Not(claim))  # 找反例；unsat 代表反例不存在 = 定理成立
print(s.check())

print("-- 4. 同一個式子拿掉 d > 0：")
s = Solver()
s.add(Not(claim))
r = s.check()
print(r, s.model() if r == sat else "")

print("-- 5. SMT-LIB 的 div 和 Python 的 // 在除數為負時不同")
for p, q in [(-7, 2), (-7, -2), (7, -2)]:
    print(f"   {p:>2} div {q:>2}: z3={simplify(IntVal(p) / IntVal(q))}  python={p // q}")
