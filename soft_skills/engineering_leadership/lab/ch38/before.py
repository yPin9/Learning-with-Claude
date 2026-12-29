"""裁減以外的做法各值多少。一次性的現金要換算：要撐 24 個月，一次多 2 塊錢只等於每年省 1 塊錢。"""
import csv
import sys

from base38 import HERE, F, W, cash_if_nothing, gap


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    if not rows:
        raise ValueError("清單是空的")
    for i, r in enumerate(rows, 2):
        if empty := [k for k, v in r.items() if not (v or "").strip()]:
            raise ValueError(f"第 {i} 列「{r['item']}」沒有填：{'、'.join(empty)}")
        if r["kind"] not in ("每年", "一次"):
            raise ValueError(f"第 {i} 列要寫「每年」或「一次」")
        r["counts"] = float(r["wan"]) * (1 if r["kind"] == "每年" else .5)
    return rows


if __name__ == "__main__":
    rows = load(sys.argv[1] if len(sys.argv) > 1 else HERE / "others.csv")
    need = gap(cash_if_nothing(2027, 3)) / W
    print(f"[要補的] 2027-03-31 的現金 {cash_if_nothing(2027, 3)/W:,.0f} 萬，要 24 個月，一年得改善 {need:,.0f} 萬")
    for r in rows:
        print(f"  {r['kind']} {float(r['wan']):4.0f} 萬 → 算 {r['counts']:3.0f} 萬｜{r['item']}｜要先點頭：{r['agree']}")
    got = sum(r["counts"] for r in rows)
    left = need - got
    print(f"[全部都做到] 合計 {got:,.0f} 萬，還差 {left:,.0f} 萬＝目前年收入的 {left*W/F['arr']:.1%}，或 {left*W/F['avg_annual_contract']:.0f} 家平均客戶")
