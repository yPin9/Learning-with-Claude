"""統一要多久回本。人日全部是假設：（樂觀、中間、悲觀）。"""
ITEMS = {   # 統一一次要付、統一後每年少付、統一後每年多付（少了彈性）
    "日誌格式（auth 與單體）": ((2, 4, 8), (12, 8, 4), (0, 0, 1)),
    "部署方式（腳本與 Actions）": ((6, 10, 18), (16, 10, 6), (0, 1, 2)),
    "前端框架（Vue 與 React）": ((40, 60, 120), (12, 8, 4), (0, 1, 2)),
    "內部小工具的語言": ((8, 15, 25), (4, 2, 1), (1, 3, 6)),
}


def years(once, save, lose): return once / (save - lose) if save > lose else None


def show(y): return "不會回本" if y is None else f"{y * 12:.0f} 個月" if y < 2 else f"{y:.0f} 年"


if __name__ == "__main__":
    print("要統一的東西：樂觀／中間／悲觀")
    for name, (once, save, lose) in ITEMS.items():
        print(f"  {name}：" + "／".join(show(years(*x)) for x in zip(once, save, lose)))
