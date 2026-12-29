"""檢查器有沒有牙齒：拿一份過得了的答案，一次弄壞一處，看結論會不會變。"""
import copy
import json
from datetime import date, timedelta

from ch43.prr import ITEMS, LAB, review

READY = date(2027, 4, 23)
GOOD = json.loads((LAB / "ch43/services/group-order-ready.json").read_text(encoding="utf-8"))


def ways():
    """逐一產生 (弄壞什麼, 壞掉的服務檔, 哪一天看)。"""
    def broken(f):
        s = copy.deepcopy(GOOD)
        f(s)
        return s
    for k, (_, q, days, by) in ITEMS.items():
        if by == "資料":
            continue
        yield f"清空：{q}", broken(lambda s: s["answers"].pop(k)), READY
        yield f"不適用但沒理由：{q}", broken(lambda s: s["answers"].update({k: {"na": "不用"}})), READY
        if days:
            yield f"沒有日期：{q}", broken(lambda s: s["answers"][k].pop("date")), READY
            yield f"證據不存在：{q}", broken(lambda s: s["answers"][k].update(evidence="ch43/evidence/no.md")), READY
            yield f"日期自己改新：{q}", broken(lambda s: s["answers"][k].update(date="2027-04-23")), READY
    yield "沒登記寫到哪些資料", broken(lambda s: s.pop("datasets")), READY
    yield "沒登記會到期的東西", broken(lambda s: s.pop("expiry_used_by")), READY
    yield "到期清單的名字寫錯", broken(lambda s: s.update(expiry_used_by=["附款"])), READY
    yield "拿掉放行簽名", broken(lambda s: s.pop("waivers")), READY
    yield "放行的人就是負責人", broken(lambda s: s["waivers"][0].update(by="佩珊")), READY
    yield "放行沒有理由", broken(lambda s: s["waivers"][0].update(why=" ")), READY
    yield "放行過期", copy.deepcopy(GOOD), date(2027, 5, 1)


if __name__ == "__main__":
    base = review(GOOD, READY)[2]
    print(f"[沒有弄壞的時候] {base}")
    assert base.startswith("有條件上"), base
    out = [(name, review(s, day)[2]) for name, s, day in ways()]
    missed = [n for n, v in out if not v.startswith(("不能上", "還不知道"))]
    print(f"[弄壞 {len(out)} 處] 抓到 {len(out) - len(missed)}，放過 {len(missed)}" + "".join(f"\n  放過　{n}" for n in missed))
    print("[同一份答案，什麼都不改，過一陣子再看]")
    s = copy.deepcopy(GOOD)
    s["waivers"][0]["until"] = "2099-01-01"                       # 先不管簽名到期，只看證據變舊
    for d in (0, 60, 120, 200, 400):
        _, res, v = review(s, READY + timedelta(days=d))
        new = [f"{ITEMS[k][1]}（{w}）" for k, (x, w) in res.items() if x == "不通過" and k != "restore"]
        print(f"  {d:3} 天後　過期 {sum(x == '過期' for x, _ in res.values())} 題　{v.split('，')[0]}" + "".join(f"　{n}" for n in new))
    lie = copy.deepcopy(GOOD)
    lie["answers"]["absent"] = {"answer": "會處理"}
    lie["answers"]["rollout"] = {"answer": "小心一點"}
    print(f"[抓不到的] 把兩題改成「會處理」「小心一點」→ {review(lie, READY)[2]}")
    raise SystemExit(1 if missed else 0)
