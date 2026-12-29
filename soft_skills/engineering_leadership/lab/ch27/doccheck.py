"""文件檢查：有決定、有擁有人、有失效日、有反對意見。用法：uv run python ch27/doccheck.py 檔案.md [...]

0＝都通過、1＝有缺、2＝沒給檔案或讀不到。它看得到欄位，看不到內容是不是真的。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY, fields, vague

ASK = [("決定", ("決定",)), ("擁有人", ("擁有人", "決定的人")), ("失效日", ("失效日", "回看日")), ("反對意見", ("反對意見",))]


def check(text):
    f, bad = fields(text), []
    get = lambda names: next((f[n] for n in names if f.get(n)), "")
    for label, names in ASK:
        if not get(names): bad.append(f"沒有{label}")
    if (w := vague(get(("決定",)))): bad.append(f"決定裡有空話：{'、'.join(w)}")
    owner = get(("擁有人", "決定的人"))
    if owner and any(n in owner for n in NOBODY): bad.append(f"擁有人是「{owner}」，要是一個人")
    end = get(("失效日", "回看日"))
    if end and not re.search(r"\d{4}-\d{2}-\d{2}", end): bad.append(f"失效日「{end}」不是日期")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2: print("用法：doccheck.py 檔案.md [...]"); sys.exit(2)
    try: got = [(Path(a).name, check(Path(a).read_text(encoding="utf-8"))) for a in sys.argv[1:]]
    except OSError as e: print(f"讀不到：{e.filename}"); sys.exit(2)
    for name, bad in got: print(f"{'✗' if bad else '✓'} {name}" + (f"：{'；'.join(bad)}" if bad else ""))
    sys.exit(any(b for _, b in got))
