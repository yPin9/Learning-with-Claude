"""多錄的那一位：2026 年十月底給國棟的兩個方案，後來怎麼了。"""
from money34 import T3, W, loaded_annual
from ellab.data import rows, people

P = {p["person_id"]: p for p in rows("people")}
cost = lambda i: loaded_annual(P[i]["monthly_salary"]) / W

if __name__ == "__main__":
    a, b = cost("P42"), cost("P14")
    print(f"[要拿回來的] 同事 P42，一年 {a:.0f} 萬")
    print(f"  甲：司機隊 P14 的缺不補，一年 {b:.0f} 萬，還差 {a-b:.0f} 萬")
    print(f"  乙：雲端與工具合計少 {a:.0f} 萬，要少 {a/(1250+520):.1%}；平台隊估 20 人日，不保證")
    print("[司機隊的行動工程師]", "、".join(f"{d}：{n} 位" for d, n in
          ((d.strftime('%Y-%m-%d'), sum(p['role'] == '行動' for p in people(on=d, team='司機隊'))) for d in (T3.replace(year=2026, month=11, day=1), T3))))
