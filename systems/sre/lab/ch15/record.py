"""檢查一份事故紀錄：有沒有一段時間沒有人指揮、更新斷了多久、任務有沒有人和期限。

uv run python -m ch15.record ch15/actual.md [--now 12:25]     有問題 exit 1；檔案讀不懂 exit 2
還沒結束的事故用 --now 說明現在幾點。
"""
import re
import sys

EVERY = 15
CLOCK = r"(\d\d):(\d\d)"


def mins(t):
    m = re.match(CLOCK + r"(?!\d)", t.strip())        # 後面可以加註解
    return int(m[1]) * 60 + int(m[2]) if m and int(m[1]) < 24 and int(m[2]) < 60 else None


def show(m):
    return f"{m // 60:02}:{m % 60:02}"


def parse(text):
    head = dict(re.findall(r"^(嚴重度|影響|宣告|結束)：[ \t]*(.*)$", text, re.M))
    part = {k: re.findall(r"^- (.+)$", body, re.M) for k, body in re.findall(r"^## (\S+)\n(.*?)(?=^## |\Z)", text, re.S | re.M)}
    if set(head) != {"嚴重度", "影響", "宣告", "結束"} or set(part) != {"角色", "任務", "更新"}:
        raise ValueError("欄位或段落不齊，請從 template.md 開始")
    return head, part


def problems(text, now=None):
    head, part = parse(text)
    out = [f"{k}沒有填" for k in ("嚴重度", "影響") if not head[k].strip()]
    start, end = mins(head["宣告"]), mins(head["結束"]) or (mins(now) if now else None)
    if start is None:
        return out + ["宣告時間沒有填，後面都無法檢查"]
    if end is None:
        return out + ["沒有結束時間：事故還在進行就要給 --now"]
    ic = [m for x in part["角色"] if (m := re.match(CLOCK + r" 指揮：(\S+?)(（.*）)?$", x))]
    if not ic:
        out.append("整場沒有指揮")
    else:
        first = int(ic[0][1]) * 60 + int(ic[0][2])
        if first > start:
            out.append(f"{show(start)}～{show(first)} 沒有指揮（{first - start} 分鐘）")
        out += [f"{m[1]}:{m[2]} 換成{m[3]}指揮，沒有寫對方確認接手" for m in ic[1:] if "確認" not in (m[4] or "")]
    if not any("溝通：" in x for x in part["角色"]):
        out.append("沒有人負責溝通")
    for x in part["任務"]:
        f = [c.strip() for c in x.split("｜")]
        if len(f) != 4 or not re.match(CLOCK + r" \S+$", f[0]):
            out.append(f"任務看不懂：{x[:20]}")
            continue
        due = re.match(CLOCK + " 前", f[2])
        if not due:
            out.append(f"{f[0]}：「{f[1]}」沒有說幾點前回報")
        elif int(due[1]) * 60 + int(due[2]) < end and not f[3].removeprefix("結果：").strip():
            out.append(f"{f[0]}：「{f[1]}」過了 {due[1]}:{due[2]} 還沒有結果")
    ups = [int(m[1]) * 60 + int(m[2]) for x in part["更新"] if (m := re.match(CLOCK, x))]
    marks = [start, *sorted(ups), end]
    out += [f"{show(a)}～{show(b)} 沒有任何更新（{b - a} 分鐘）" for a, b in zip(marks, marks[1:]) if b - a > EVERY]
    return out


def main(argv):
    now = argv[argv.index("--now") + 1] if "--now" in argv else None
    try:
        bad = problems(open(argv[0], encoding="utf-8").read(), now)
    except (OSError, ValueError, IndexError) as e:
        print(f"讀不懂：{e}")
        return 2
    print(f"{argv[0]}" + (f"（現在 {now}）" if now else ""))
    for x in bad:
        print(f"  缺　{x}")
    print(f"  {'通過' if not bad else f'{len(bad)} 個問題'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
