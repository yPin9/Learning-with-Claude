#!/usr/bin/env python3
"""Ch 37：用 WCAG 2.2 的相對亮度公式算原型裡每組前景／背景色的對比。

  cd ai/ai_pm/lab
  uv run python scripts/contrast.py                                  # 預設檢查 index.html 與 states.html
  uv run python scripts/contrast.py artifacts/prototype/index-a11y.html artifacts/prototype/states-a11y.html

公式（WCAG 2.2 的 relative luminance 與 contrast ratio 定義）：
  每個色版 c = 0–255 / 255；c <= 0.04045 時 c/12.92，否則 ((c+0.055)/1.055)^2.4
  L = 0.2126 R + 0.7152 G + 0.0722 B
  對比 = (L亮 + 0.05) / (L暗 + 0.05)
門檻：一般文字 4.5（SC 1.4.3）；大字（>= 24px，或 >= 18.66px 且粗體）3；
介面元件的邊界、焦點外框這類非文字資訊 3（SC 1.4.11）。比值只捨去不進位（4.499 算 4.49，不通過）。

色組清單 PAIRS 是人看 CSS 寫的（哪個顏色畫在哪個顏色上，要看版面才知道，程式猜不出來）；
腳本另外做一件事：掃 HTML 裡出現的每個 #色碼，沒有出現在任何一組、也沒有列在 EXCLUDED 的就報錯，
避免改了 CSS、新增顏色卻沒算到。原生表單元件（日期、時間欄的「--:-- --」等）的灰字由瀏覽器畫，
CSS 裡沒有色碼，這支腳本算不到，要靠 axe 或人看。
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parents[1]
DEFAULT = [LAB / "artifacts/prototype/index.html", LAB / "artifacts/prototype/states.html"]

# (前景, 背景, 種類, 字級說明, 用在哪裡)；種類：text／large／ui（非文字 3:1）／exempt（停用元件，1.4.3 豁免）／ref（參考，不判）
PAIRS = [
    ("#1a1a1a", "#ffffff", "text", "16px", "內文、輸入框文字、切換器下拉選單文字"),
    ("#4a4a4a", "#ffffff", "text", "13.6px 粗體", "次要文字：頁首 h1、dt 欄名、時間欄小標、說明文字 .help"),
    ("#ffffff", "#7a1f00", "text", "16px 粗體", "置頂橫幅「這是原型」"),
    ("#ffffff", "#1f4fbf", "text", "16px 粗體", "主要按鈕文字"),
    ("#ffffff", "#163a8f", "text", "16px 粗體", "主要按鈕 hover"),
    ("#1f4fbf", "#ffffff", "text", "16px 粗體", "次要按鈕文字"),
    ("#163a8f", "#eef2fb", "text", "16px 粗體", "次要按鈕 hover"),
    ("#ffffff", "#6b6b6b", "exempt", "16px 粗體", "停用的按鈕（載入中的「送出／找會議室」）"),
    ("#3d2e00", "#fff4cc", "text", "14.4px", "原型切換器、原型說明、states 的「暫定」標籤"),
    ("#7a1010", "#ffffff", "text", "16px 粗體", "「（必填）」、欄位錯誤訊息"),
    ("#7a1010", "#fdecea", "text", "16px", "錯誤框（逾時、後端驗證失敗）"),
    ("#14532d", "#e7f6ec", "text", "16px", "成功框「預約已建立」"),
    ("#1a1a1a", "#f3f5fa", "text", "16px", "states：例句按鈕、「為什麼推薦這間」區塊內文"),
    ("#4a4a4a", "#f3f5fa", "text", "15.2px 粗體", "states：「為什麼推薦這間」裡的 h4 小標"),
    ("#1a1a1a", "#e6eaf4", "text", "16px", "states：例句按鈕 hover"),
    ("#767676", "#ffffff", "ui", "1px 邊框", "輸入框、下拉選單的邊框（辨識欄位位置）"),
    ("#8a6d00", "#fff4cc", "ui", "1px 邊框", "切換器下拉選單的邊框"),
    ("#1f4fbf", "#ffffff", "ui", "2px 邊框／底色", "按鈕邊界（次要按鈕的框、主要按鈕的底色對白底）"),
    ("#b35900", "#ffffff", "ui", "3px 外框", "鍵盤焦點外框，畫在白底上"),
    ("#b35900", "#fff4cc", "ui", "3px 外框", "鍵盤焦點外框，畫在切換器的黃底上"),
    ("#b35900", "#f3f5fa", "ui", "3px 外框", "states：例句按鈕的焦點外框（外框在白底與淺灰底之間，取較差的一邊）"),
    ("#c8c8c8", "#ffffff", "ref", "1px 邊框", "states：例句按鈕的框（按鈕有文字，邊框不是辨識必要資訊，1.4.11 不要求；列出來給試用時對照）"),
    ("#f3f5fa", "#ffffff", "ref", "底色", "states：例句按鈕底色對白底（同上，參考）"),
]

# 出現在 CSS 但不需要達到對比門檻的顏色，附理由
EXCLUDED = {
    "#c8c8c8": "卡片與區塊的裝飾邊框（拿掉也不影響辨識；states 例句按鈕的那一處列在 PAIRS 的 ref）",
    "#e3a7a1": "錯誤框的裝飾邊框（錯誤框靠底色、文字與 role=alert 辨識）",
    "#9bd3ae": "成功框的裝飾邊框",
    "#e6eaf4": "states：載入中進度條的軌道（aria-hidden，狀態由文字說明）；例句按鈕 hover 底色列在 PAIRS",
    "#eef2fb": "次要按鈕 hover 底色（列在 PAIRS 的 hover 那組）",
}


def lin(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def luminance(hex_: str) -> float:
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def ratio(fg: str, bg: str) -> float:
    a, b = luminance(fg), luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def norm(c: str) -> str:
    c = c.lower()
    return "#" + "".join(ch * 2 for ch in c[1:]) if len(c) == 4 else c


def floor2(x: float) -> str:
    return f"{math.floor(x * 100) / 100:.2f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="*", default=[str(p) for p in DEFAULT])
    a = ap.parse_args()

    need = {"text": 4.5, "large": 3.0, "ui": 3.0}
    print(f"{'#':>2}  {'前景':8} {'背景':8} {'對比':>6}  {'門檻':>4}  {'結果':4}  {'字級':12} 用在哪裡")
    fails = 0
    for i, (fg, bg, kind, size, where) in enumerate(PAIRS, 1):
        r = ratio(fg, bg)
        if kind in need:
            ok = math.floor(r * 100) / 100 >= need[kind]
            verdict, th = ("通過" if ok else "不通過"), f"{need[kind]:.1f}"
            fails += 0 if ok else 1
        else:
            verdict, th = ("豁免" if kind == "exempt" else "參考"), "—"
        print(f"{i:>2}  {fg:8} {bg:8} {floor2(r):>6}  {th:>4}  {verdict:4}  {size:12} {where}")

    used = {norm(fg) for fg, *_ in PAIRS} | {norm(bg) for _, bg, *_ in PAIRS}
    missing_all = 0
    print()
    for h in a.html:
        p = pathlib.Path(h)
        src = p.read_text(encoding="utf-8")
        colors = sorted({norm(c) for c in re.findall(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", src)})
        missing = [c for c in colors if c not in used and c not in EXCLUDED]
        missing_all += len(missing)
        print(f"{p.name}：CSS 色碼 {len(colors)} 個，算過 {len([c for c in colors if c in used])} 個，"
              f"排除 {len([c for c in colors if c not in used and c in EXCLUDED])} 個，沒涵蓋 {len(missing)} 個"
              + (f"：{' '.join(missing)}" if missing else ""))
    print("排除的色碼與理由：")
    for c, why in EXCLUDED.items():
        print(f"  {c}  {why}")
    print(f"\n{len(PAIRS)} 組；判定 {sum(1 for p in PAIRS if p[2] in need)} 組，不通過 {fails} 組；沒涵蓋的色碼 {missing_all} 個")
    print("原生日期／時間欄的「--:-- --」與月曆圖示由瀏覽器繪製，CSS 沒有色碼，這裡沒算（見 axe 的 color-contrast 結果）。")
    return 1 if fails or missing_all else 0


if __name__ == "__main__":
    sys.exit(main())
