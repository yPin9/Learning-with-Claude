"""練習 C：列出 mutmut 的倖存者與它改了哪一行，並依我們讀過之後的分類分組。

用法：python survivors.py <跑過 mutmut 的目錄> [--raw]
分類表 KNOWN 是我們逐一讀過參考解答的倖存者之後寫的（練習 C 正文「倖存者分類」），以 mutant 編號對照，
所以分組模式只對「參考解答的 src」有意義；不在表裡的標成「未分類」，那正是你該去讀的。
你自己的 src 程式碼不同，mutmut 的編號會跟著變：用 --raw，只列名稱與 diff，不分組。
"""

import subprocess
import sys

# mutant 名稱（去掉 tabsplit. 前綴）的前綴 -> 分類
KNOWN = {
    "錯誤訊息文字（規格沒定義）": [
        *(f"allocate.x_allocate__mutmut_{n}" for n in (10, 11, 12, 14, 15, 16)),
        *(f"settle.x_settle__mutmut_{n}" for n in (4, 5, 6)),
        "money.xǁMoneyǁ__post_init____mutmut_2",
        *(f"money.x_parse_amount__mutmut_{n}" for n in (2, 5, 8, 19, 35)),
        *(f"parse.x_parse_line__mutmut_{n}" for n in (7, 8, 9, 14, 24, 25, 26)),
        "fx.x_convert__mutmut_5",
    ],
    "零頭給誰：docstring 允許的其他給法（Ch 27：規格太弱）": [f"allocate.x_allocate__mutmut_{n}" for n in (27, 29, 32, 33)],
    "輸入檢查：負權重、人數上限 50（規格沒寫）": [f"allocate.x_allocate__mutmut_{n}" for n in (1, 2, 13)],
    "settle 的處理順序與迴圈條件：輸出仍滿足 S1–S3（等價或規格等價）": [
        f"settle.x_settle__mutmut_{n}" for n in (9, 11, 12, 14, 17, 19, 21, 22, 23, 27, 28, 29, 52, 58)],
    "Money.__str__ 的格式（-0.00、3000.0 JPY；規格沒定義）": [f"money.xǁMoneyǁ__str____mutmut_{n}" for n in (6, 7, 19)],
    "parse_line：兩個「 for 」、重複的名字（規格沒定義，Ch 16 第三處歧義）": ["parse.x_parse_line__mutmut_3", "parse.x_parse_line__mutmut_29"],
}
WHERE = {m: k for k, ms in KNOWN.items() for m in ms}


def main() -> None:
    d = sys.argv[1]
    raw = "--raw" in sys.argv
    out = subprocess.run([sys.executable, "-m", "mutmut", "results"], cwd=d, capture_output=True, text=True).stdout
    surv = [l.split(":")[0].strip() for l in out.splitlines() if l.strip().endswith(": survived")]
    groups: dict[str, list[str]] = {}
    for m in surv:
        diff = subprocess.run([sys.executable, "-m", "mutmut", "show", m], cwd=d, capture_output=True, text=True).stdout
        change = " → ".join(l[1:].strip().split("  #")[0] for l in diff.splitlines() if l[:2] in ("- ", "+ "))
        short = m.removeprefix("tabsplit.")
        line = f"  {short}: {change}"
        groups.setdefault("（不分組）" if raw else WHERE.get(short, "未分類：去讀它"), []).append(line)
    for k, lines in groups.items():
        print(f"{k}：{len(lines)}")
        print("\n".join(lines))
    print(f"倖存者合計 {len(surv)}")


if __name__ == "__main__":
    main()
