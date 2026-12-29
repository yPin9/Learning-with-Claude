"""檢查一張審查卡有沒有認真填。用法：review.py [卡片.json …]（不給就檢查 ch41/cards/ 全部）
看得到：漏答、敷衍、沒有出處、打平點沒有數字、沒有故事、該退回卻沒退。
看不到：答案是不是真的。結束碼：0 全部可簽或有條件可簽、1 有退回或沒填好、2 沒檢查到。"""
import json
import re
import sys
from pathlib import Path

from questions import QUESTIONS

HERE = Path(__file__).parent / "cards"
EMPTY = re.compile(r"^(是|否|有|沒有|無|ok|n/?a|已(考慮|控制|確認|檢查).{0,6}|沒(有)?問題|應該(沒|還).{0,6}|略)[。.！!]?$", re.I)
SAY = {"ok": "過", "ask": "要問", "no": "不過", "na": "不適用"}


def problems(card):
    """卡片沒填好的地方。這裡只看形式。"""
    out, got = [], card.get("answers", {})
    for q, _, _, _, _ in QUESTIONS:
        a = got.get(q)
        if not a: out.append(f"{q} 沒有答"); continue
        text, src = a.get("answer", "").strip(), a.get("source", "").strip()
        if a.get("mark") not in SAY: out.append(f"{q} 的判定要是 ok、ask、no、na 之一")
        if EMPTY.match(text) or not text or (a.get("mark") == "ok" and len(text) < 8): out.append(f"{q} 的答案太敷衍：「{text}」")
        if a.get("mark") == "ok" and not src: out.append(f"{q} 說過了，但沒寫在哪裡看到的")
    if "A1" in got and got["A1"].get("mark") == "ok" and not re.search(r"\d", got["A1"].get("answer", "")): out.append("A1 說過了，但打平點沒有數字")
    if "C2" in got and "如果" not in got["C2"].get("answer", ""): out.append("C2 沒有故事（要有「如果……」）")
    return out


def verdict(card):
    a, must = card["answers"], [q for q, _, _, m, _ in QUESTIONS if m]
    stop = [q for q in must if a[q]["mark"] in ("no", "ask")]
    rest = [q for q in a if a[q]["mark"] in ("no", "ask") and q not in stop]
    if stop: return "退回", stop, rest
    return ("有條件可簽" if rest else "可簽"), stop, rest


def main(files):
    files = [Path(f) for f in files] or sorted(HERE.glob("*.json"))
    if not files or not all(f.exists() for f in files): print("沒有卡片可以檢查"); return 2
    red = 0
    for f in files:
        card = json.loads(f.read_text(encoding="utf-8"))
        bad = problems(card)
        if bad: red = 1; print(f"✗ {f.stem}（{card.get('claim', '沒寫宣稱')}）卡片沒填好\n    " + "\n    ".join(bad)); continue
        v, stop, rest = verdict(card); final = card.get("final", v)
        over = v == "退回" and final != "退回"
        if over and not card.get("why"): red = 1; print(f"✗ {f.stem}：有必過題沒過，卻寫「{final}」，也沒有理由"); continue
        red |= final == "退回"
        note = "；".join(x for x in (f"必過題沒過 {'、'.join(stop)}" if stop else "", f"其他待補 {'、'.join(rest)}" if rest else "", f"改判理由：{card['why']}" if over else "") if x)
        print(f"{'✗' if final == '退回' else '✓'} {f.stem}（{card['claim']}）\n    {final}{'；' + note if note else ''}")
    return red


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
