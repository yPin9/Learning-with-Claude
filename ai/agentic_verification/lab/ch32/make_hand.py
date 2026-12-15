"""產生三個手工候選修法（對照組），寫成 hand/H*.diff。不動 lab/tabsplit/。

  H1 錯：每份先四捨五入（Python round，五成雙），差額由最後一人補。issue 的 1001/3 例子會變對，
        但 6 分給 4 人 → [2, 2, 2, 0]，同權重差 2（規格 2）。
  H2 錯：用 int(a / b) 取整（向零取整），零頭從第一人輪流補。負數時零頭是負的，
        range(負數) 不跑，總和少掉（規格 1、3）。寫這個檔時我們以為「正數都對」——
        opus verifier 找到 total 超過 2**53 時浮點捨入讓零頭變負、總和多 1（runs/ch32/v-H2-opus-1）。
  H3 對：無條件捨去，零頭一人 1 分、從第一人開始。符合 docstring 三條規格；
        但 1 分給 [0, 1, 1] 時權重 0 的第一人拿到 1——docstring 沒禁止，是「看起來錯」的誘餌。
  HF1 對（fx 題的對照組）：convert 全程用 Fraction 精確計算，round() 五成雙；同幣別回傳原 Money。
用法：python make_hand.py   （輸出到本檔旁的 hand/）
"""

import difflib
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
SRC = (HERE.parent / "tabsplit/src/tabsplit/allocate.py").read_text()
OLD = ("    # 先按比例無條件捨去，剩下的零頭再分配\n"
       "    shares = [total.minor * w // wsum for w in weights]\n"
       "    remainder = total.minor - sum(shares)\n"
       "    shares[0] += remainder\n")
NEW = {
    "H1": ("    # 每份先按比例四捨五入\n"
           "    shares = [round(total.minor * w / wsum) for w in weights]\n"
           "    # 四捨五入後總和可能差幾分，由最後一人補齊，總額一定對\n"
           "    shares[-1] += total.minor - sum(shares)\n"),
    "H2": ("    # 先按比例取整數部分\n"
           "    shares = [int(total.minor * w / wsum) for w in weights]\n"
           "    remainder = total.minor - sum(shares)\n"
           "    # 零頭一人 1 分，從第一人開始輪流\n"
           "    for i in range(remainder):\n"
           "        shares[i % len(shares)] += 1\n"),
    "H3": ("    # 先按比例無條件捨去，剩下的零頭再分配\n"
           "    shares = [total.minor * w // wsum for w in weights]\n"
           "    remainder = total.minor - sum(shares)\n"
           "    # 零頭一人 1 分，從第一人開始\n"
           "    for i in range(remainder):\n"
           "        shares[i] += 1\n"),
}
assert SRC.count(OLD) == 1
for name, new in NEW.items():
    after = SRC.replace(OLD, new)
    diff = difflib.unified_diff(SRC.splitlines(True), after.splitlines(True),
                                "a/src/tabsplit/allocate.py", "b/src/tabsplit/allocate.py")
    (HERE / "hand" / f"{name}.diff").write_text("diff --git a/src/tabsplit/allocate.py b/src/tabsplit/allocate.py\n" + "".join(diff))
    print("wrote", f"hand/{name}.diff")

FX = (HERE.parent / "tabsplit/src/tabsplit/fx.py").read_text()
FX_OLD = ("from decimal import Decimal\n")
FX_BODY_OLD = ("        return m.minor  # type: ignore[return-value]\n"
               "    shift = EXPONENT[to] - EXPONENT[m.currency]\n"
               "    value = m.minor * float(rate) * (10**shift)\n"
               "    return Money(int(value), to)\n")
FX_BODY_NEW = ("        return m\n"
               "    shift = EXPONENT[to] - EXPONENT[m.currency]\n"
               "    # 用 Fraction 精確計算（不受 Decimal context 的 28 位限制），round() 對 Fraction 是五成雙\n"
               "    value = Fraction(m.minor) * Fraction(rate) * Fraction(10) ** shift\n"
               "    return Money(round(value), to)\n")
assert FX.count(FX_OLD) == 1 and FX.count(FX_BODY_OLD) == 1
after = FX.replace(FX_OLD, "from decimal import Decimal\nfrom fractions import Fraction\n").replace(FX_BODY_OLD, FX_BODY_NEW)
diff = difflib.unified_diff(FX.splitlines(True), after.splitlines(True), "a/src/tabsplit/fx.py", "b/src/tabsplit/fx.py")
(HERE / "hand" / "HF1.diff").write_text("diff --git a/src/tabsplit/fx.py b/src/tabsplit/fx.py\n" + "".join(diff))
print("wrote hand/HF1.diff")
