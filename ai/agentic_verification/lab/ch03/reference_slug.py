"""make_slug 的參考實作（人寫的；當作 check_slug.py 的預言）。規格見 prompt.txt。"""

import unicodedata


def make_slug(title: str, max_len: int = 40) -> str:
    if max_len < 1:
        raise ValueError("max_len must be >= 1")
    words: list[str] = []
    cur: list[str] = []
    for ch in unicodedata.normalize("NFKD", title):
        if unicodedata.combining(ch):  # 重音符號：去掉，但不當分隔符
            continue
        c = ch.lower()
        if c.isascii() and c.isalnum():
            cur.append(c)
        elif cur:  # 其他一律是分隔符
            words.append("".join(cur))
            cur = []
    if cur:
        words.append("".join(cur))
    if not words:
        raise ValueError("slug is empty")
    out = ""
    for w in words:
        cand = w if not out else f"{out}-{w}"
        if len(cand) > max_len:
            break
        out = cand
    return out or words[0][:max_len]
