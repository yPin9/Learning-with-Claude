"""中英文混排時把欄位對齊：中文字算兩格。"""
from unicodedata import east_asian_width


def width(s):
    return sum(2 if east_asian_width(c) in "WF" else 1 for c in s)


def pad(s, n, right=False):
    gap = " " * max(0, n - width(str(s)))
    return gap + str(s) if right else str(s) + gap
