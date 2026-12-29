"""用真的 Prometheus 規則引擎跑單元測試，再逐一弄壞規則，確認測試會變紅。需要 promtool。"""
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch02.text import pad

HERE = Path(__file__).resolve().parent
BREAK = [                                             # (弄壞什麼, 原文, 換成)
    ("快規則少打一個小數點", "ratio:1h > 13.44 * 0.005", "ratio:1h > 134.4 * 0.005"),
    ("忘記乘上容許的比例", "ratio:1h > 13.44 * 0.005", "ratio:1h > 13.44"),
    ("把快規則降到 6，沒有更新測試", "13.44 * 0.005", "6 * 0.005"),
    ("拿掉五分鐘的短窗", "          and checkout:bad_ratio:5m > 13.44 * 0.005\n", ""),
    ("拿掉「至少三次失敗」", '          and sum(increase(checkout_total{phase="normal",result="bad"}[1h])) >= 3\n', ""),
    ("平日的規則混進開賣流量", '{phase="normal"', '{phase=~"normal|onsale"'),
    ("開票的那條改成叫人", "{severity: ticket}", "{severity: page}"),
    ("刪掉「沒有資料」那條", "absent(checkout_total)", "vector(0) > 1"),
]


def test(rules):
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "rules.yml").write_text(rules, encoding="utf-8")
        (Path(d) / "t.yml").write_text((HERE / "rules.test.yml").read_text(encoding="utf-8"), encoding="utf-8")
        r = subprocess.run(["promtool", "test", "rules", str(Path(d) / "t.yml")], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


def main():
    good = (HERE / "rules.yml").read_text(encoding="utf-8")
    for name, a, _ in BREAK:
        assert a in good, f"找不到要弄壞的地方：{name}"
    with ThreadPoolExecutor(3) as ex:
        (code, log), *broken = ex.map(test, [good] + [good.replace(a, b) for _, a, b in BREAK])
    print(f"[promtool test rules] 六組測試：{'通過' if code == 0 else '失敗'}")
    if code:
        raise SystemExit(log)
    print(f"[弄壞規則，測試要變紅] {len(BREAK)} 種")
    for (name, _, _), (code, _) in zip(BREAK, broken):
        print("  " + pad(name, 32) + ("測試沒有發現" if code == 0 else "變紅"))
    if any(code == 0 for code, _ in broken):
        raise SystemExit("有一種壞法沒有被發現，測試不夠")


if __name__ == "__main__":
    main()
