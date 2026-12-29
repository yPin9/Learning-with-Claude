"""草稿說「沒有注意到」的那些事，當天有誰、在幾點第一次說出來？只看聊天室（含告警）與那天早上的呼叫。"""
from ch02.text import pad
from srelab.data import rows

ASK = [("座位服務的排程", ("排程", "統計工作")), ("重試", ("重試", "放大")), ("座位服務的 CPU", ("（seat）", "座位服務 CPU")),
       ("座位服務的隊伍", ("隊伍",)), ("做完已經沒有人在等", ("逾時",)), ("訂單服務 worker 全滿", ("worker 全滿",)),
       ("早上有上版", ("上版", "早上那版"))]
MOMENTS = ("12:15", "12:26", "12:33", "12:44")


def first(words, chat):
    return next(((r["time"], r["who"]) for r in chat if any(w in r["text"] for w in words)), None)


def main():
    chat = rows("inc25/chat")
    print(f"[當天的紀錄裡，第一次有人說出來] 聊天室 {len(chat)} 則，{chat[0]['time']}～{chat[-1]['time']}")
    known = {}
    for name, words in ASK:
        known[name] = hit = first(words, chat)
        print("  " + pad(name, 24) + (f"{hit[0]}　{hit[1]}" if hit else "整天都沒有出現"))
    print("[動手的那一刻，已經有人說過的] 其他的都是事後才知道的")
    for t in MOMENTS:
        have = [n for n, h in known.items() if h and h[0] <= t]
        print(f"  {t}　" + "、".join(have))


if __name__ == "__main__":
    main()
