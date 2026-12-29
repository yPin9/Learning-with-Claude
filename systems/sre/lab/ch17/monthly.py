"""同一個二月，給主辦單位看的三個數字。時間單位是分鐘；沒有人下單的分鐘不算。"""
from srelab import slo
from srelab.traffic import load, minute

SCOPES = (("二月整個月", "2027-02-01 00:00", "2027-03-01 00:00"), ("2/19 當天", "2027-02-19 00:00", "2027-02-20 00:00"),
          ("2/19 12:00～13:00", "2027-02-19 12:00", "2027-02-19 13:00"))


def main():
    total, bad = load("checkout")
    print("[送出訂單的成功率，合約提案的目標是 99%]")
    for name, a, b in SCOPES:
        i, j = minute(a), minute(b)
        t, x = sum(total[i:j]), sum(bad[i:j])
        print(f"  {name}：{slo.sli(t, x):.1%}（{t:,.0f} 筆送出，{x:,.0f} 筆失敗）")


if __name__ == "__main__":
    main()
