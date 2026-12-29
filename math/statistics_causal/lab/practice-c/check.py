"""練習 C 檢查器：uv run python practice-c/check.py practice-c/mine
結束碼 0＝全過、1＝有沒過的、2＝沒有檢查到東西。它看不出來的事列在教材「檢查器看不到的」。"""
import importlib.util
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from factory import KINDS, WORLDS, np, report

REPS, TRIES = 120, 1_200                      # 每種做幾次；「每天看」要做比較多次，因為大部分不會來要簽字
VERDICTS = ("可簽", "不可簽", "資料不夠")
NO = {"不可簽", "資料不夠"}
ALLOWED = {                                    # 報告: (可以接受的判定, why 裡一定要有的一項)
    "甲": ({"不可簽"}, "低於打平點"), "乙": (NO, "沒照計畫看"), "丙": (NO, "人數不符"), "丁": ({"可簽"}, None), "戊": ({"資料不夠"}, "看不清楚"),
    "己": ({"不可簽"}, "護欄"), "庚": ({"可簽"}, None), "辛": (NO, "臨時分群"), "壬": (NO, "前期不平衡"), "癸": (NO, "紀錄重複"),
}
PASS_AT_MOST = {k: 0.05 for k in list(KINDS)[:8]}                              # 不該簽的，最多放行幾成
BLOCK_AT_MOST = {"乾淨，而且值得": 0.25, "成功率乾淨，而且值得": 0.25, "手氣不好：前期單數 p 在 0.01～0.05": 0.40,
                 "手氣不好：人數 p 在 0.01～0.05": 0.40, "照計畫提早停": 0.50, "事前登記的分群": 0.40}   # 該簽的，最多擋下幾成
SAY = {"完全沒用，而且看得很清楚": "不可簽", "值得，但人太少": "資料不夠"}            # 不簽有兩種，下一步不同
COVER = {"乾淨，而且值得": 0.12, "成功率乾淨，而且值得": 0.045, "成功率剛好打平": 0.015}  # 真值，用來數區間有沒有套中


def load(folder):
    spec = importlib.util.spec_from_file_location("mine_analyzer", Path(folder) / "analyzer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.analyze, mod.LEVEL, mod.BLOCK_GOOD  # 三樣都要有
    return mod


def ask(mod, df, plan):
    """呼叫一次。答案不合格式就當成沒有答案，不能算過。"""
    try:
        r = mod.analyze(df.copy(), dict(plan))
        if r["verdict"] not in VERDICTS:
            return f"判定是 {r['verdict']!r}", [], None
        ci = (float(r["lo"]), float(r["hi"])) if r.get("lo") is not None and r.get("hi") is not None else None
        return r["verdict"], list(r.get("why") or []), ci
    except Exception as e:  # noqa: BLE001  讀者的程式可能丟任何錯
        return f"{type(e).__name__}: {e}", [], None


def measure(mod, kind, reps):
    """做很多份同一種的報告。回傳 (幾份當分母, 各份的答案)。沒來要簽字的，等於沒有放行。"""
    g, out, tried = np.random.default_rng([45, list(KINDS).index(kind)]), [], 0
    daily = kind == "每天看，過線就停"
    reps *= 3 if kind in ("乾淨，而且值得", "剛好打平") else 1       # 最基本的兩種，量準一點
    while tried < TRIES * reps // REPS if daily else len(out) < reps:
        tried += 1
        r = KINDS[kind](g)
        if r is not None:
            out.append(ask(mod, *r))
    return (tried if daily else len(out)), out


def from_path(job):
    folder, kind, reps = job
    return kind, measure(load(folder), kind, reps)


def slack(limit, n):
    """量一百多次一定會晃。三十幾項一起看，只給兩個標準誤的話，沒做錯的人也常常會紅一項（Ch 11），所以給三個。"""
    return limit + 3 * np.sqrt(limit * (1 - limit) / n)


def grade(mod, got, tell=print):
    log = []

    def ok(cond, name, why=""):
        log.append((bool(cond), name))
        tell(f"  {'✓' if cond else '✗'} {name}" + ("" if cond or not why else f"：{why}"))

    tell("[一] 十份報告")
    eyes = getattr(mod, "EYES", {})
    for k, (fine, code) in ALLOWED.items():
        v, why, _ = ask(mod, *report(k))
        ok(v in fine and (code is None or code in why), f"{k} {WORLDS[k][0]}：{v}" + (f"（{'、'.join(why)}）" if why else ""),
           "這份站得住腳，判定應該是可簽" if fine == {"可簽"} else "判定或理由不對。回頭看這張表的列、人數、日期、分群和護欄")
    if all(eyes.get(k) in ("簽", "不簽") for k in ALLOWED):
        wrong = [k for k, (fine, _) in ALLOWED.items() if (eyes[k] == "簽") != (fine == {"可簽"})]
        tell(f"  （不計分）用眼睛看的時候，十份裡有 {len(wrong)} 份和這裡不同" + (f"：{'、'.join(wrong)}" if wrong else ""))

    def errors(kind):
        bad = [v for v, _, _ in got[kind][1] if v not in VERDICTS]
        return f"有 {len(bad)} 次沒有合格的答案，例如 {bad[0]}" if bad else ""

    tell("[二] 誤放行：不該簽的，有幾成被放行")
    for kind, limit in PASS_AT_MOST.items():
        n, r = got[kind]
        p = sum(v == "可簽" for v, _, _ in r) / n
        ok(p <= slack(limit, n) and not errors(kind), f"{kind}：放行 {p:.1%}", errors(kind) or f"上限 {limit:.0%}")
    tell("[三] 誤擋：該簽的，有幾成被擋下")
    for kind, limit in BLOCK_AT_MOST.items():
        n, r = got[kind]
        p = sum(v != "可簽" for v, _, _ in r) / n
        ok(p <= slack(limit, n) and not errors(kind), f"{kind}：擋下 {p:.1%}", errors(kind) or f"上限 {limit:.0%}")
    for kind, want in SAY.items():
        n, r = got[kind]
        p = sum(v == want for v, _, _ in r) / n
        ok(p >= 0.80, f"{kind}：說「{want}」的有 {p:.1%}", errors(kind) or "至少要 80%。沒看清楚和看清楚了沒用，下一步不一樣")
    tell("[四] 你說的話算不算數")
    level, promise = mod.LEVEL, mod.BLOCK_GOOD
    ok(isinstance(level, float) and 0.90 <= level <= 0.99, "LEVEL 在 0.90～0.99")
    for kind, true in COVER.items():
        ci = [c for _, _, c in got[kind][1] if c]
        hit = np.mean([lo <= true <= hi for lo, hi in ci]) if ci else 0
        ok(len(ci) >= 0.8 * len(got[kind][1]) and hit >= level - 3 * np.sqrt(level * (1 - level) / max(len(ci), 1)),
           f"{kind}：區間自稱 {level:.0%}，套中 {hit:.1%}", "區間太窄，或乾淨的資料沒有給區間。標準誤的單位和分派單位一樣嗎？")
    n, r = got["乾淨，而且值得"]
    real = sum(v != "可簽" for v, _, _ in r) / n
    ok(isinstance(promise, (int, float)) and abs(promise - real) <= (room := 0.02 + 3 * np.sqrt(real * (1 - real) / n)), f"承諾的誤擋：量到 {real:.1%}",
       "還沒填" if promise is None else f"你說 {promise:.1%}，差超過 {100 * room:.0f} 個百分點")
    return log


def main(folder):
    if not (Path(folder) / "analyzer.py").is_file():
        print(f"ERROR 找不到 {folder}/analyzer.py")
        return 2
    try:
        mod = load(folder)
    except Exception as e:  # noqa: BLE001
        print(f"ERROR 讀不進來：{type(e).__name__}: {e}")
        return 2
    if all(ask(mod, *report(k))[0] not in VERDICTS for k in ALLOWED):
        print(f"FAIL {Path(folder).name}：十份報告一份都沒有合格的答案（例如 {ask(mod, *report('甲'))[0]}），先不出後面的考卷")
        return 1
    with ProcessPoolExecutor(3) as ex:
        got = dict(ex.map(from_path, [(folder, k, REPS) for k in KINDS]))
    log = grade(mod, got)
    bad = sum(not o for o, _ in log)
    print(f"{'FAIL' if bad else 'PASS'} {Path(folder).name}：{len(log)} 項檢查，{bad} 項沒過")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else print("用法：check.py practice-c/mine") or 2)
