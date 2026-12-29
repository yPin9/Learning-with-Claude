"""值班：多久輪一次，和今晚壞掉的那一塊，值班的人剛好會不會。"""
from health import areas, engineers

from ellab.data import TEAMS


def fit(who, where):
    """每一塊壞掉的機會相同、每人輪到的機會相同時，值班的人剛好能獨自處理的比例。"""
    return sum(p in r["alone"] for r in where for p in who) / (len(who) * len(where))


if __name__ == "__main__":
    print("            幾週輪一次  今晚值班的人剛好會")
    for t in TEAMS:
        who = engineers(t)
        print(f"  {t}        {len(who)}          {fit(who, areas(t)):.0%}")
    both = engineers("司機隊") + engineers("溫控隊")
    print(f"  司機＋溫控合併  {len(both)}         {fit(both, areas('司機隊') + areas('溫控隊')):.0%}")
    both = engineers("帳務隊") + engineers("平台隊")
    print(f"  帳務＋平台合併  {len(both)}         {fit(both, areas('帳務隊') + areas('平台隊')):.0%}")
