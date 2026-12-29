"""拒絕也要花錢：在不同的地方丟，還剩多少力氣做正事。用算的，不是模擬。

一台服務每秒有 capacity 份力氣，做完一筆要 1 份，拒絕一筆要 cost 份。
做完的 g 滿足 g + cost × (進來 − g) = capacity。
"""
CAPACITY = 100


def goodput(offered, cost):
    if offered <= CAPACITY:
        return offered
    return max(0.0, (CAPACITY - cost * offered) / (1 - cost))


def stage(offered, door, cost):
    """門口先擋到剩每秒 door 筆，才進到服務裡面。"""
    return goodput(min(offered, door), cost)


if __name__ == "__main__":
    loads = (100, 200, 500, 1000, 2000)
    print(f"[每秒做完幾筆] 服務每秒有 {CAPACITY} 份力氣")
    print("  進來的筆數" + "".join(f"{x:7,}" for x in loads) + "   拒絕一筆花掉正常工作的")
    for cost, where in ((0.5, "50%：驗過登入、查過資料庫才說滿了"), (0.1, "10%：讀完請求、記一行日誌就回 503"),
                        (0.02, " 2%：一收到就回 503，不查任何東西")):
        print("            " + "".join(f"{goodput(x, cost):7.0f}" for x in loads) + f"   {where}")
    print("            " + "".join(f"{stage(x, 110, 0.1):7.0f}" for x in loads) + "   門口（別的機器）先擋到剩 110，裡面用 10% 那種")
