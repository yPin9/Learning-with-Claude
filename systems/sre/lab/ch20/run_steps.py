"""檢查一本手冊，並且真的照著做一次。

uv run python -m ch20.run_steps 手冊.md                 只檢查寫法、列出步驟，不執行任何指令
uv run python -m ch20.run_steps 手冊.md --practice      對本機的練習服務逐步執行，每一步比對「預期看到」
   加 --change renamed|moved|paid|seat-broken           先改動服務，看手冊會停在哪一步
   加 --twice                                           每個改動的指令都送兩次，看結果一不一樣
0 通過、1 有問題、2 讀不到。指令只准 curl，而且只准打練習服務。
"""
import argparse
import re
import shlex
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

from ch20.shop import serve

TODAY, FRESH = date(2027, 3, 25), 90
MUST = ("什麼時候用", "先確認", "步驟", "停止條件", "升級給誰")
VAGUE = "平常|適當|看情況|視情況|小心|慢慢|過一下|老問題|正常的話|有問題找"
OPS = {"<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
       "=": lambda a, b: a == b}


def parse(text):
    """回傳 [(標題, 內容)] 與步驟 [(標題, 指令清單, 條件清單, 模式, 次數)]。"""
    secs = [(m[1].strip(), m[2]) for m in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S)]
    steps = []
    for title, body in secs:
        cmd = re.search(r"^```sh\n(.*?)^```", body, re.M | re.S)
        exp = re.search(r"^```expect(?: (wait|hold)=(\d+))?\n(.*?)^```", body, re.M | re.S)
        if cmd or exp or title.startswith("步驟"):
            steps.append((title, cmd[1].strip().splitlines() if cmd else [], exp[3].split() if exp else [],
                          exp[1] if exp else None, int(exp[2] or 1) if exp else 1, "不一樣時" in body))
    return secs, steps


def lint(text, today=TODAY):
    secs, steps = parse(text)
    out = [f"缺「{m}」這一段" for m in MUST if not any(t.startswith(m) and b.strip() for t, b in secs)]
    for title, cmd, exp, _, _, other in steps:
        out += [f"{title}：沒有{what}" for what, ok in (("可以貼上的指令", cmd), ("預期看到什麼", exp), ("不一樣時怎麼辦", other)) if not ok]
    for line in text.splitlines():
        if m := re.search(VAGUE, line):
            out.append(f"第一次來的人看不懂：「{line.strip()[:22]}」（{m.group()}）")
        if re.search(r"等 ?\d+ ?分鐘再", line):
            out.append(f"寫了時間，沒有寫看到什麼才繼續：「{line.strip()[:22]}」")
    m = re.search(r"上次照做：(\d{4}-\d\d-\d\d)", text)
    if not m:
        out.append("沒有「上次照做」的日期")
    elif not 0 <= (age := (today - date.fromisoformat(m[1])).days) <= FRESH:
        out.append(f"上次照做是 {age} 天前，超過 {FRESH} 天" if age > 0 else "上次照做的日期在未來")
    return out


def allowed(line, base):
    argv = shlex.split(line.replace("$OPS", base))
    urls = [a for a in argv if "://" in a]
    if argv[0] != "curl" or len(urls) != 1 or not urls[0].startswith(base + "/") or re.search(r"[;|&`]", line.split('"')[0]):
        raise PermissionError(f"不執行：{line}")
    return argv


def fails(conds, output):
    got, bad = dict(re.findall(r"(\w+)=([\d.]+)", output)), []
    for c in conds:
        k, op, v = re.fullmatch(r"(\w+)(<=|>=|<|>|=)([\d.]+)", c).groups()
        if k not in got or not OPS[op](float(got[k]), float(v)):
            bad.append(f"{c}（看到 {k}={got[k]}）" if k in got else f"{c}（沒有看到 {k}）")
    return bad


def practice(steps, change, twice):
    with serve(change) as (base, shop), tempfile.TemporaryDirectory() as tmp:
        for _, cmd, *_ in steps:                    # 先全部檢查過，再動手
            for line in cmd:
                allowed(line, base)

        def curl(line):
            r = subprocess.run(allowed(line, base), cwd=tmp, capture_output=True, text=True, timeout=10)
            return (r.stdout or r.stderr).strip()

        for title, cmd, exp, mode, times, _ in steps:
            for line in cmd[:-1]:
                for _ in range(2 if twice else 1):
                    curl(line)
            for look in range(1, times + 1):
                out = curl(cmd[-1])
                bad = fails(exp, out)
                if (mode == "wait") != bool(bad):      # wait：成立就走；hold：每次都要成立
                    break
            print(f"  {'不符' if bad else '相符'}　{title}　→　{out}" + (f"（看了 {look} 次）" if look > 1 else ""))
            if bad:
                print(f"        預期 {'；'.join(bad)}。停在這裡，後面的步驟沒有做")
                return 1
        print(f"  做完。放行 {shop.release}%，隊伍 {shop.queue:.0f} 筆，成功率 {shop.ok()}%")
    return 0


def main(argv):
    p = argparse.ArgumentParser(usage=__doc__)
    p.add_argument("file")
    p.add_argument("--practice", action="store_true")
    p.add_argument("--change", default="", choices=["", "renamed", "moved", "paid", "seat-broken"])
    p.add_argument("--twice", action="store_true")
    a = p.parse_args(argv)
    try:
        text = Path(a.file).read_text(encoding="utf-8")
    except OSError as e:
        print(f"沒有檢查：{e}")
        return 2
    bad, (_, steps) = lint(text), parse(text)
    print(f"[{Path(a.file).name}] {len(steps)} 個可以執行的步驟，寫法問題 {len(bad)} 個")
    for b in bad:
        print("  " + b)
    if bad or not steps:
        return 1
    if not a.practice:
        for title, cmd, exp, _, _, _ in steps:
            print(f"  {title}　{len(cmd)} 個指令，看 {'、'.join(exp)}")
        print("  以上只是列出來，沒有執行任何指令，不代表手冊還有效。加 --practice 才會照做")
        return 0
    print(f"[照著做] 練習服務{'，先改動：' + a.change if a.change else ''}{'，改動的指令都送兩次' if a.twice else ''}")
    try:
        return practice(steps, a.change, a.twice)
    except PermissionError as e:
        print(f"  {e}（只准 curl 練習服務）")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
