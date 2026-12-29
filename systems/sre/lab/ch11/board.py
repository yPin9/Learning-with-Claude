"""兩張純文字儀表板。用法：python -m ch11.board new 12:12　或　old；--last 12:00 模擬監控停在那一刻。"""
import sys

from ch02.text import pad
from ch11.model import CAPACITY, ONSALE_TARGET, TARGET, age, events, series

BLOCKS = "▁▂▃▄▅▆▇█"
# 舊儀表板的機器數字不在紀錄裡，是照聊天室（「座位服務 CPU 還是滿的」）補的，只用來示範版面
MACHINES = {"order-1": (34, 71, 48), "order-2": (36, 70, 47), "order-3": (33, 73, 48), "seat-1": (100, 64, 39),
            "seat-2": (99, 66, 39), "browse-1": (61, 58, 52), "browse-2": (58, 57, 52), "gate-1": (4, 31, 22),
            "report-1": (47, 52, 81)}


def spark(values, top):
    return "".join("·" if v is None else BLOCKS[min(7, int(v / top * 7.999))] for v in values)


def old():
    print("平台總覽")
    for i, name in enumerate(("CPU", "記憶體", "磁碟")):
        cells = [pad(f"{m} {v[i]}%", 15) for m, v in MACHINES.items()]
        print("  " + pad(name, 8) + "".join(cells[:5]))
        print("  " + pad("", 8) + "".join(cells[5:]))
    print("  健康檢查　● 9/9 正常　　　本月可用率　● 99.99%　　　資料庫連線　118")
    print("  網路 MB/s　進 42　出 310　　錯誤日誌／分　37　　　　　全站請求／分　12,914")


def state(value, target):
    return "沒有事件" if value is None else "正常" if value >= target else "▲ 低於目標"


def new(now, last=None):
    data = series(min(now, last) if last else now)
    seen = list(data)
    m, late = data[seen[-1]], age(now, seen[-1])
    if late > 2:
        print(f"█ 看不見：資料停在 {seen[-1]}，已經 {late} 分鐘沒有更新。下面不顯示數字，請改看外部探測與客服進線")
        return
    print(f"開演　{now}　資料到 {seen[-1]}")
    print("[旅程] 使用者做得到嗎")
    for name, key, target in (("送出訂單（開賣中）", "ok", ONSALE_TARGET), ("查活動", "browse", TARGET["browse"]),
                              ("入場驗票", "gate", TARGET["gate"])):
        v = m[key]
        print("  " + pad(name, 20) + pad("—" if v is None else f"{v:.1%}", 8, True) + pad(f"目標 {target:.1%}", 14, True)
              + "  " + pad(state(v, target), 12) + spark([data[t][key] for t in seen[-20:]], 1))
    if m["held"]:
        print(f"  　成功率只算放進來的人；另外有 {m['held']:.0%} 的人被擋在排隊頁")
    print("[變更與事件] 今天")
    for t, what in events(now)[-4:]:
        print(f"  {t}　{what}")
    print("[下單經過的服務] 哪一段撐不住")
    print(f"  入口 → 訂單　每分鐘 {m['offered']:,.0f} 筆")
    print(f"  訂單 → 座位　每分鐘 {m['seat']:,.0f} 筆，做得完 {CAPACITY:,}（{m['seat'] / CAPACITY:.0%}）　"
          f"{'▲ 超過' if m['seat'] > CAPACITY else '正常'}　{spark([data[t]['seat'] for t in seen[-20:]], 24000)}")
    print(f"  每筆訂單讓座位服務被打　{m['amp']:.1f} 次，平常 1.0　　{'▲ 放大' if m['amp'] > 1.5 else '正常'}　"
          f"{spark([data[t]['amp'] for t in seen[-20:]], 10)}")
    print(f"  座位服務排隊　{m['queue']:,.0f} 筆，要做 {m['queue'] / CAPACITY:.0f} 分鐘　　{'▲ 太長' if m['queue'] > CAPACITY / 60 else '正常'}")


def main(argv):
    last = argv[argv.index("--last") + 1] if "--last" in argv else None
    if argv[:1] == ["old"]:
        return old()
    if argv[:1] == ["new"] and len(argv) > 1:
        return new(argv[1], last)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
