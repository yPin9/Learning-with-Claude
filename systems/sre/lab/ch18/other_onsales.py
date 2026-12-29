"""同一個每天中午都跑的排程，二月有三場大型開賣，只有一場倒了。「原因是排程」解釋得了嗎？"""
from concurrent.futures import ProcessPoolExecutor

from srelab import onsale
from srelab.traffic import load, minute

DAYS = {"2027-02-05": 48, "2027-02-12": 36, "2027-02-19": 60}      # 每場尖峰每秒幾筆：traffic.ONSALES 的規模 × 60


def model(peak):
    """第 5 分鐘的成功率。用 INC-25 的模型，座位服務一樣慢 90 秒，只換人潮。"""
    return onsale.table(onsale.run(onsale.Setup(peak=peak, minutes=6)))[5][3]


def main():
    total, bad = load("checkout")
    with ProcessPoolExecutor(3) as ex:
        sim = dict(zip(DAYS, ex.map(model, DAYS.values())))
    print("            第一分鐘送出　第一小時成功率　模型說第 5 分鐘的成功率")
    for day in DAYS:
        a = minute(f"{day} 12:00")
        n, k = sum(total[a:a + 60]), sum(bad[a:a + 60])
        print(f"  {day[5:].replace('-', '/')}　　　　{total[a]:5,}　　　　　　{1 - k / n:6.2%}　　　　　　　{sim[day]:4.0%}")


if __name__ == "__main__":
    main()
