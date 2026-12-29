"""2026 年 12 份提案：誰決定、花幾天、後來有沒有被推翻。紀錄是虛構的，而且只有 12 筆。"""
import csv
from datetime import date
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
END = date(2026, 12, 31)


def load():
    with open(HERE / "rfcs.csv", encoding="utf-8", newline="") as f:
        out = list(csv.DictReader(f))
    if not out:
        raise ValueError("沒有任何提案")
    for r in out:
        for k in ("opened", "decided", "reversed_on"):
            r[k] = date.fromisoformat(r[k]) if r[k] else None
        r["days"] = ((r["decided"] or END) - r["opened"]).days
    return out


if __name__ == "__main__":
    data = load()
    print("寫明的規則          件數  到定案幾天（一件一個數字）         中位數  後來被推翻")
    for rule in ("沒寫誰決定", "五位主管都要同意", "一個人決定"):
        g = [r for r in data if r["rule"] == rule]
        days = "、".join(f"{r['days']}{'' if r['decided'] else '（還沒定案）'}" for r in g)
        print(f"  {rule:　<8}  {len(g)}   {days:　<18}  {median(r['days'] for r in g):4.0f}    {sum(bool(r['reversed_by']) for r in g)}")
    back = [r for r in data if r["reversed_by"]]
    print(f"[被推翻的 {len(back)} 件] " + "；".join(f"{r['id']} 定案 {(r['reversed_on'] - r['decided']).days} 天後，{r['reversed_by']}" for r in back) + f"；寫下理由的 {sum(r['reason_written'] == '1' for r in back)} 件")
