"""職涯階梯檢查器：uv run python ch13/ladder_check.py 階梯.md

檢查：三軸有寫、每級至少三個看得到的行為、有附日期與來源的例子、沒有拿年資當條件、
相鄰兩級不是同一句話換形容詞。看不到的是：標準高低對不對、行為是不是真的重要。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields, sections

RELATIVE = ["優秀", "良好", "卓越", "更大", "更多", "更複雜", "更強", "積極", "成熟"]


def behaviors(body):
    return dict(re.findall(r"^- \[(E\d-\d)\] (.+)$", body, re.M))


def similarity(a, b):
    """兩段文字共用多少「相鄰兩字」；1 表示完全一樣。"""
    g = lambda t: {t[i:i + 2] for i in range(len(t) - 1)}
    clean = [g(re.sub(r"[^\u4e00-\u9fffA-Za-z]", "", " ".join(x.values()))) for x in (a, b)]
    return len(clean[0] & clean[1]) / max(1, len(clean[0] | clean[1]))


def check(text):
    bad, sec = [], sections(text)
    levels = {k[:2]: v for k, v in sec.items() if re.match(r"E\d ", k)}
    if len(levels) < 2:
        return ["至少要有兩個職級才能比較"], {}
    for lv, body in levels.items():
        f, b = fields(body), behaviors(body)
        bad += [f"{lv} 沒有寫「{k}」" for k in ("範圍", "模糊度", "影響") if not f.get(k)]
        if len(b) < 3: bad.append(f"{lv} 只有 {len(b)} 個行為，至少三個")
        if not re.search(r"\[\d{4}-\d{2}-\d{2}\].*來源：", f.get("例子", "")): bad.append(f"{lv} 沒有附日期與來源的例子")
        if m := re.search(r"年資|滿[一二三四五六七八九十\d]+年", body): bad.append(f"{lv} 拿時間當條件：{m[0]}")
        if w := [x for x in RELATIVE if x in body]: bad.append(f"{lv} 用了要跟別級比才有意義的詞：{'、'.join(w)}")
    keys, sim = sorted(levels), {}
    for a, b in zip(keys, keys[1:]):
        sim[f"{a}/{b}"] = s = similarity(behaviors(levels[a]), behaviors(levels[b]))
        if s > .3: bad.append(f"{a} 與 {b} 的行為有 {s:.0%} 重複，看不出差別")
    return bad, sim


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：ladder_check.py 階梯.md")
    p = Path(sys.argv[1])
    bad, sim = check(p.read_text(encoding="utf-8"))
    print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else "｜相鄰兩級的重複：" + "、".join(f"{k} {v:.0%}" for k, v in sim.items())))
    for b in bad: print("   - " + b)
    sys.exit(1 if bad else 0)
