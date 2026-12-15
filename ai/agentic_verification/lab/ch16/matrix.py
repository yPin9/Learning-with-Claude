"""Ch 16：把一個 property 測試檔跑在一整排 tabsplit 變體上，印出「哪個 property 抓到哪個 bug」。

用法：python matrix.py <tabsplit 目錄> <工作目錄> <測試檔> [<測試檔> ...]
變體（全部是副本，建在工作目錄裡）：
  orig        原版 tabsplit（B1–B8 都在）
  fixed       B1–B8 全修好（fixes.py）
  only-Bk     只留 Bk，其餘修好（k = 1..8）
  alt-last    fixed，但 allocate 的零頭改成「從名單最後面開始給」——也符合 A1、A2
  alt-rotate  fixed，但零頭的起點隨總額輪動——也符合 A1、A2
  lit         fixed，但 B2、B4 照另一種合法解讀修（fixes.LITERAL：字面位數、同幣別也套匯率）
  lit-only-Bk lit，但留下 Bk（k = 2、3、4）
判定：在 fixed 和 lit 上都紅 = 誤報；只在其中一個上紅 = 只在某一種解讀下成立；
      fixed、lit 都過但 alt-* 紅 = 比規格嚴（誤報）；在 only-Bk（或 lit-only-Bk）上紅 = 抓到 Bk。
"""

import pathlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from fixes import ALLOC_NEW, BUGS, make_variant

HERE = pathlib.Path(__file__).resolve().parent
LIT_BUGS = ["B2", "B3", "B4"]
ALT = {
    "alt-last": ALLOC_NEW.replace("(-(total.minor * weights[i] % wsum), i)", "(-(total.minor * weights[i] % wsum), -i)"),
    "alt-rotate": ALLOC_NEW.replace("(-(total.minor * weights[i] % wsum), i)",
                                    "(-(total.minor * weights[i] % wsum), (i - total.minor) % len(weights))"),
}


def build(src: pathlib.Path, work: pathlib.Path) -> dict[str, pathlib.Path]:
    v = {"orig": make_variant(src, work / "orig", set(BUGS)), "fixed": make_variant(src, work / "fixed", set())}
    for b in BUGS:
        v[f"only-{b}"] = make_variant(src, work / f"only-{b}", {b})
    v["lit"] = make_variant(src, work / "lit", set(), literal=True)
    for b in LIT_BUGS:
        v[f"lit-only-{b}"] = make_variant(src, work / f"lit-only-{b}", {b}, literal=True)
    for name, body in ALT.items():
        d = make_variant(src, work / name, set())
        p = d / "src/tabsplit/allocate.py"
        p.write_text(p.read_text().replace(ALLOC_NEW, body))
        v[name] = d
    return v


def run(variant: pathlib.Path, tests: pathlib.Path, xml: pathlib.Path) -> dict[str, str]:
    """回傳 {測試名: pass/FAIL/ERR}。ERR = 收集失敗、import 錯、health check 等「不是斷言失敗」的情況。"""
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
                    str(tests.name)], cwd=tests.parent, capture_output=True, text=True,
                   env={"PYTHONPATH": str(variant / "src"), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    out: dict[str, str] = {}
    if not xml.exists():
        return out
    for tc in ET.parse(xml).getroot().iter("testcase"):
        name = tc.get("name", "")
        f, e = tc.find("failure"), tc.find("error")
        if e is not None:
            out[name] = "ERR"
        elif f is not None:
            msg = (f.get("message") or "")
            # Hypothesis 的 health check / 產生器自己出錯，不算「抓到」
            out[name] = "ERR" if ("FailedHealthCheck" in msg or "Unsatisfiable" in msg or "InvalidArgument" in msg) else "FAIL"
        else:
            out[name] = "pass"
    if not out:
        out["<collection>"] = "ERR"
    return out


def main() -> None:
    src, work = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    variants = build(src, work)
    cols = list(variants)
    for tf in map(pathlib.Path, sys.argv[3:]):
        tdir = work / f"tests-{tf.stem}"
        tdir.mkdir()
        (tdir / "conftest.py").write_text((HERE / "props/conftest.py").read_text())
        (tdir / tf.name).write_text(tf.read_text())
        with ThreadPoolExecutor(4) as ex:
            res = dict(zip(cols, ex.map(lambda c: run(variants[c], tdir / tf.name, work / f"{tf.stem}-{c}.xml"), cols)))
        names = sorted({n for r in res.values() for n in r}, key=lambda n: list(res["orig"]).index(n) if n in res["orig"] else 999)
        width = max(len(n) for n in names) + 1
        short = {"orig": "orig", "fixed": "fixd", **{f"only-{b}": b for b in BUGS}, "alt-last": "alt1",
                 "alt-rotate": "alt2", "lit": "lit", **{f"lit-only-{b}": "L" + b[1:] for b in LIT_BUGS}}
        print(f"== {tf.name}（. = 通過，X = 斷言失敗，E = 錯誤/未執行）")
        print(" " * width + " ".join(f"{short[c]:>4}" for c in cols) + "   判定")
        for n in names:
            cells = [res[c].get(n, "ERR") for c in cols]
            sym = {"pass": ".", "FAIL": "X", "ERR": "E"}
            fail = lambda c: res[c].get(n) == "FAIL"  # noqa: E731
            caught = [b for b in BUGS if fail(f"only-{b}")]
            caught_lit = [b for b in LIT_BUGS if fail(f"lit-only-{b}")]
            if any(res[c].get(n, "ERR") == "ERR" for c in cols):
                verdict = "錯誤（不計）"
            elif fail("fixed") and fail("lit"):
                verdict = "誤報：fixd、lit 兩種解讀下都紅"
            elif fail("fixed"):
                verdict = "只在字面解讀下成立" + ("；抓到 " + " ".join(caught_lit) if caught_lit else "")
            elif fail("lit"):
                verdict = "只在實作的解讀下成立" + ("；抓到 " + " ".join(caught) if caught else "")
            elif fail("alt-last") or fail("alt-rotate"):
                bad = [short[c] for c in ("alt-last", "alt-rotate") if fail(c)]
                verdict = f"誤報：比規格嚴（{','.join(bad)} 也合法）"
            elif caught or caught_lit:
                verdict = "抓到 " + " ".join(sorted(set(caught) | set(caught_lit), key=BUGS.index))
            elif fail("orig"):
                verdict = "原版紅，但無法歸因"
            else:
                verdict = "什麼都沒抓到"
            print(f"{n:<{width}}" + " ".join(f"{sym[x]:>4}" for x in cells) + "   " + verdict)
        print()


if __name__ == "__main__":
    main()
