"""拿真的 Prometheus（promtool test rules）對答案：重置、桶的百分位、原生直方圖。需要 promtool。"""
import json
import math
import random
import subprocess
import tempfile
from pathlib import Path

from ch02.text import pad
from ch08.buckets import SETS, days
from ch08.averages import hist, q
from srelab.sim import pct

SCHEMA = 3                                      # 每一格的上界是前一格的 2^(1/8) ≈ 1.09 倍


def native(values):
    """原生直方圖：第 i 格是 (base^(i-1), base^i]。回傳 (第一格的 i, [每格次數])。"""
    base = 2 ** 2 ** -SCHEMA
    idx = [math.ceil(math.log(v, base)) for v in values]
    lo = min(idx)
    out = [0] * (max(idx) - lo + 1)
    for i in idx:
        out[i - lo] += 1
    return lo, out


def native_quantile(p, lo, counts):
    """格子內用指數內插，和 Prometheus 對原生直方圖的做法相同。"""
    base, rank, seen = 2 ** 2 ** -SCHEMA, p * sum(counts), 0
    for i, c in enumerate(counts, lo):
        if seen + c >= rank:
            return base ** (i - 1 + (rank - seen) / c)
        seen += c


def check(series, wants):
    """series: {序列: 讀數}；wants: [(查詢, 預期)]。回傳 promtool 同不同意。"""
    doc = {"evaluation_interval": "1m", "tests": [{
        "interval": "1m", "input_series": [{"series": k, "values": v} for k, v in series.items()],
        "promql_expr_test": [{"expr": f"round({e}, 0.001)", "eval_time": "4m",            # 比到小數第三位
                              "exp_samples": [{"labels": "{}", "value": math.floor(v * 1000 + 0.5) / 1000}]}
                             for e, v in wants]}]}
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "test.yml"
        f.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")       # JSON 也是合法的 YAML
        r = subprocess.run(["promtool", "test", "rules", str(f)], capture_output=True, text=True)
    return r.returncode == 0, r.stdout + r.stderr


def main():
    xs = days(random.Random(3))["INC-03 那晚（付安變慢）"]
    series, wants, rows = {"c_total": "0 40 80 10 50"}, [("resets(c_total[5m])", 1), ("increase(c_total[4m])", 120)], []
    for i, (name, b) in enumerate(SETS.items()):
        row, est = hist(xs, b), q(hist(xs, b), 0.99, b)
        for up, c in zip(b + ("+Inf",), row):
            series[f'b{i}_bucket{{le="{up}"}}'] = f"{c}x4"
        wants.append((f"histogram_quantile(0.99, b{i}_bucket)", est))
        rows.append((name, len(b) + 3, est))
    lo, counts = native(xs)
    est = native_quantile(0.99, lo, counts)
    series["nh"] = f"{{{{schema:{SCHEMA} sum:{sum(xs)} count:{len(xs)} offset:{lo} buckets:[{' '.join(map(str, counts))}]}}}}x4"
    wants.append(("histogram_quantile(0.99, nh)", est))
    rows.append((f"原生直方圖（{sum(c > 0 for c in counts)} 格有東西）", 1, est))
    ok, log = check(series, wants)
    print(f"[真的 Prometheus 對答案] 真的 p99 是 {pct(xs, 99):.1f} 秒")
    print("  " + pad("桶", 34) + pad("時間序列", 10, True) + pad("估出 p99", 12, True))
    for name, n, e in rows:
        print("  " + pad(name, 34) + pad(str(n), 10, True) + pad(f"{e:.1f}", 12, True))
    print(f"  上面的估計和 Prometheus 的 histogram_quantile {'一致' if ok else '不一致'}")
    if not ok:
        raise SystemExit(log)
    print("  每分鐘的讀數 0 40 80 10 50，實際增加 130；increase(…[4m]) 回 120")
    bad, _ = check(series, [("increase(c_total[4m])", 130)])
    print(f"  把預期改成 130 再跑：{'沒有抓到，檢查壞了' if bad else '測試失敗，表示這個檢查有牙齒'}")
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
