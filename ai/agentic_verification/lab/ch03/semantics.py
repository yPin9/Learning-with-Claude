"""看起來對、其實語意不同：agent（和人）最常默默用錯的幾個 Python 內建行為。"""

import re

title = "Crème 與 Rust_2"
print("1", re.sub(r"[\W_]+", "-", title.lower()))                 # \W 在 str 上是 Unicode 語意
print("2", re.sub(r"[\W_]+", "-", title.lower(), flags=re.ASCII))  # 加 re.ASCII 才是 [^a-zA-Z0-9_]
print("3", title.encode("ascii", "ignore").decode())               # 非 ASCII 直接消失，不留分隔
for s in ("42", "²", "٣", "４２"):
    try:
        n = int(s)
    except ValueError:
        n = "ValueError"
    print("4", repr(s), "isdigit:", s.isdigit(), " int():", n)
print("5", "straße".upper(), len("straße"), len("straße".upper()))
print("6", bool("False"), bool(""), bool("0"))
