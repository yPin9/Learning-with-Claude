"""練習 D 的稽核：重用 Ch 26 的 audit.py（禁用構造 F、無本體宣告 B、標頭逐字比對 S），再加兩條練習 D 的規則。

用法：python -I audit_pd.py spec <Spec.dfy>        規格檔：F、B，外加 Sum 必須和起始檔逐字相同
      python -I audit_pd.py impl <Allocate.dfy>    實作檔：F、B、S（Allocate 標頭），外加只准 include "Spec.dfy"、
                                                    不准重新定義 Sum/Pre/Post
沒有發現時印 clean、結束碼 0；有發現時逐條印出、結束碼 1。
"""
import pathlib
import re
import sys

sys.dont_write_bytecode = True     # 不在 lab/ch26/ 留下 __pycache__（python -I 會忽略 PYTHONDONTWRITEBYTECODE）

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "ch26"))
import audit  # noqa: E402  lab/ch26/audit.py

START = HERE.parent / "start"


def check_spec(src: str) -> list[str]:
    code = audit.strip_comments(src)
    found = [f"F {label} x{len(re.findall(rx, code))}" for rx, label in audit.FORBIDDEN if re.search(rx, code)]
    found += [f"B bodyless {d}" for d in audit.bodyless(src)]
    if audit.spec_pieces((START / "Spec.dfy").read_text())["Sum"] not in audit.norm(code):
        found.append("S Sum 被改過（Sum 是鎖住的）")
    for name in ("Pre", "Post"):
        if not re.search(rf"^\s*predicate\s+{name}\b", code, re.M):
            found.append(f"S 找不到非 ghost 的 predicate {name}（check.sh 要把它編譯成 Python 執行）")
    return found


def check_impl(src: str) -> list[str]:
    found = audit.audit((START / "Allocate.dfy").read_text(), src)
    code = audit.strip_comments(src)
    for inc in re.findall(r'^\s*include\s+"([^"]*)"', code, re.M):
        if inc != "Spec.dfy":
            found.append(f'I include "{inc}"（只准 include "Spec.dfy"）')
    for m in audit.DECL.finditer(code):
        if m.group(2) in ("Sum", "Pre", "Post"):
            found.append(f"I 重新定義了 {m.group(2)}")
    return found


if __name__ == "__main__":
    mode, path = sys.argv[1], sys.argv[2]
    f = (check_spec if mode == "spec" else check_impl)(pathlib.Path(path).read_text())
    print("clean" if not f else "; ".join(f))
    sys.exit(1 if f else 0)
