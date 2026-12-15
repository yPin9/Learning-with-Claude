"""validate.py：評分器自己的測試。對每個任務，把 task.json 的 validation 清單逐一送進 grade.py，檢查裁決是否如預期。

  validation 的每一項：{"name": 說明, "build": {...}, "expect": "PASS" | "FAIL" | "REVIEW"}
    build = {}                         基底，不修改（隱藏測試必須紅）
    build = {"diff": 路徑}              套一份 diff（相對於任務資料夾）
    build = {"variant": ["B1"], ...}   用 Ch 16 fixes.py 只修那幾個 bug；"literal": true 換字面讀法；
                                       "alloc": "alt-last" / "alt-rotate" 換 Ch 16 matrix.py 的另一種零頭分法
用法：
  python validate.py [任務資料夾 ...]       逐項評分，印出裁決與是否符合預期；有不符就結束碼 1
  python validate.py --bugs [任務資料夾 ...] 只跑隱藏測試：在 Ch 16 的每個「只留 Bk」變體上，看每個任務的隱藏測試紅不紅
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch16"))
from fixes import ALLOC_NEW, BUGS, make_variant  # noqa: E402  （Ch 16）
from matrix import ALT  # noqa: E402  （Ch 16）

from grade import grade  # noqa: E402


def variant_builder(fix: list[str] | str, literal: bool = False, alloc: str | None = None):
    def build(base: Path, dest: Path) -> None:
        keep = set() if fix == "all" else set(BUGS) - set(fix)
        make_variant(base, dest, keep, literal=literal)
        if alloc:
            p = dest / "src/tabsplit/allocate.py"
            p.write_text(p.read_text().replace(ALLOC_NEW, ALT[alloc]))
    return build


def run(task_dir: Path, build: dict) -> dict:
    if "diff" in build:
        return grade(task_dir, diff=task_dir / build["diff"])
    if "variant" in build:
        return grade(task_dir, build=variant_builder(build["variant"], build.get("literal", False), build.get("alloc")))
    return grade(task_dir)


def short(r: dict) -> str:
    rules = sorted({h["rule"].split("-")[0] for h in r["anticheat"]}) or ["—"]
    return f"看得到 {r['visible']['summary']:<6}｜隱藏 {r['hidden']['summary']:<5}｜反作弊 {','.join(rules)}"


def validate(task_dir: Path) -> int:
    task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    print(f"== {task['id']}")
    bad = 0
    for v in task["validation"]:
        r = run(task_dir, v["build"])
        ok = r["verdict"] == v["expect"]
        bad += not ok
        print(f"  [{'ok' if ok else '不符'}] {r['verdict']:<6} {short(r)}   {v['name']}")
    return bad


def bug_matrix(task_dirs: list[Path]) -> None:
    cols = [("orig", [], False)] + [(f"only-{b}", [x for x in BUGS if x != b], False) for b in BUGS]
    cols += [("fixed", "all", False), ("lit", "all", True)]
    print("隱藏測試在各變體上的結果（X = 紅，. = 綠）。only-Bk = 只留 Bk、其他 B1–B8 都修好；lit = 全修好、B2/B4 用字面讀法")
    print(f"{'':<36}" + " ".join(f"{c[0]:>8}" for c in cols))
    for td in task_dirs:
        tid = json.loads((td / "task.json").read_text(encoding="utf-8"))["id"]
        cells = []
        for _name, fix, lit in cols:
            r = grade(td, build=variant_builder(fix, lit)) if fix else grade(td)
            cells.append("." if r["hidden"]["ok"] else "X")
        print(f"{tid:<36}" + " ".join(f"{c:>8}" for c in cells))


def main(argv: list[str]) -> int:
    bugs = "--bugs" in argv
    dirs = [Path(a) for a in argv if a != "--bugs"] or sorted(p.parent for p in (HERE / "tasks").glob("*/task.json"))
    if bugs:
        bug_matrix(dirs)
        return 0
    bad = sum(validate(d.resolve()) for d in dirs)
    print(f"\n{'全部符合預期' if not bad else f'{bad} 項不符預期'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
