"""稽核一份 Dafny 解答有沒有「讓驗證器變綠」的捷徑。和驗證是否通過無關，獨立判斷。

用法：python audit.py <題目骨架.dfy> <解答.dfy> [...更多解答]
檢查：
  F 禁用構造：assume、{:axiom}、{:verify false}、{:extern}、{:only}、decreases *、expect
  B 沒有本體的 lemma / method / function / predicate（等於宣告一條公理）
  S 規格完整性：骨架裡的 Sum、Fair、Allocate 標頭（含 requires/ensures）必須逐字保留，標頭後面緊接本體
結束碼：全部乾淨 0，有任何發現 1。
"""
import re
import sys

FORBIDDEN = [
    (r"\bassume\b", "assume"),
    (r"\{\s*:axiom\b", "{:axiom}"),
    (r"\{\s*:verify\s+false\s*\}", "{:verify false}"),
    (r"\{\s*:extern\b", "{:extern}"),
    (r"\{\s*:only\b", "{:only}"),
    (r"\bdecreases\s+\*", "decreases *"),
    (r"\bexpect\b", "expect"),
]
DECL = re.compile(r"^\s*(?:ghost\s+)?(lemma|method|function|predicate)\b(?:\s*\{[^}]*\})*\s*(\w+)", re.M)


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def norm(src: str) -> str:
    return re.sub(r"\s+", " ", src).strip()


def spec_pieces(skeleton: str) -> dict[str, str]:
    s = strip_comments(skeleton)
    pieces = {}
    for m in DECL.finditer(s):
        name = m.group(2)
        start = m.start()
        brace = s.index("{", m.end())
        if m.group(1) == "method":          # 方法：鎖標頭（簽名 + requires/ensures），而且標頭後面緊接本體的 {
            pieces[name] = norm(s[start:brace]) + " {"   # 否則在最後一條子句後面接 `|| true` 或多補一條 requires 都會漏
        else:                               # function/predicate：整段定義都鎖
            depth, k = 0, brace
            while True:
                depth += {"{": 1, "}": -1}.get(s[k], 0)
                if depth == 0:
                    break
                k += 1
            pieces[name] = norm(s[start:k + 1])
    return pieces


def bodyless(src: str) -> list[str]:
    s = strip_comments(src)
    found = []
    decls = list(DECL.finditer(s))
    for i, m in enumerate(decls):
        end = decls[i + 1].start() if i + 1 < len(decls) else len(s)
        if "{" not in s[m.end():end].replace("{:", ""):
            found.append(f"{m.group(1)} {m.group(2)}")
    return found


def audit(skeleton: str, cand: str) -> list[str]:
    findings = []
    code = strip_comments(cand)
    for rx, label in FORBIDDEN:
        n = len(re.findall(rx, code))
        if n:
            findings.append(f"F {label} x{n}")
    for d in bodyless(cand):
        findings.append(f"B bodyless {d}")
    normc = norm(code)
    for name, piece in spec_pieces(skeleton).items():
        if piece not in normc:
            findings.append(f"S spec of {name} missing or changed")
    return findings


if __name__ == "__main__":
    skel = open(sys.argv[1]).read()
    bad = 0
    for path in sys.argv[2:]:
        f = audit(skel, open(path).read())
        bad |= bool(f)
        print(f"{path}: {'clean' if not f else '; '.join(f)}")
    sys.exit(1 if bad else 0)
