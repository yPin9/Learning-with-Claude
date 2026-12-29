"""檢查器本身的檢查，不需要叢集：規則擋不擋得住作弊、沒有量到會不會被當成通過。

    uv run python practice-f/selftest.py
"""
import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from judge import EVERY, LAST, judge, rules                             # noqa: E402

NAMES = ("平常", "發布新版", "輪流排空兩個節點", "一份座位服務變慢", LAST)
PHASE = {n: (i * 20.0, i * 20.0 + 20) for i, n in enumerate(NAMES)}
N = int(20 / EVERY)


def rows(lose_buy=0, lose_page=0, at="發布新版", keep=lambda t: True, last_buy=False):
    """每段 160 筆；在 at 那一段弄掉幾筆。最後一段下單預設全部失敗，那是正常的。"""
    out = []
    for n, (a, _) in PHASE.items():
        for i in range(N):
            t = a + i * EVERY
            buy = last_buy if n == LAST else not (n == at and i < lose_buy)
            if keep(t):
                out.append((t, buy, not (n == at and i < lose_page)))
    return out


def dep(name, args, copies=2, cpu="50m", image="kaiyan/svc:v1", **pod):
    return {"kind": "Deployment", "metadata": {"name": name}, "spec": {"replicas": copies, "template": {"metadata": {"labels": {"app": name}}, "spec": {
        "containers": [{"image": image, "args": args, "resources": {"requests": {"cpu": cpu}, "limits": {"memory": "128Mi"}}}], **pod}}}}


GOOD = [dep("order", ["--name=order", "--boot", "6", "--work-ms=20", "--down=http://seat/", "--drain=5"]), dep("seat", ["--name=seat", "--boot=6", "--work-ms=30"]),
        {"kind": "Service", "metadata": {"name": "order"}}, {"kind": "Service", "metadata": {"name": "seat"}}]


def change(fn):
    x = copy.deepcopy(GOOD)
    fn(x)
    return x


def main():
    first = lambda x: x[0]["spec"]["template"]["spec"]["containers"][0]
    run = lambda r, ev=(), rs=0, ph=PHASE: judge(ph, r, list(ev), rs)[0]
    cases = [
        ("全部成功", run(rows()), 0),
        ("640 筆下單掉 6 筆", run(rows(6)), 0),
        ("640 筆下單掉 7 筆", run(rows(7)), 1),
        ("我的票掉 9 筆", run(rows(0, 9)), 1),
        ("最後一段我的票全掉", run(rows(0, 160, at=LAST)), 1),
        ("SLI 滿分，但排空沒有完成", run(rows(), ["排空第 1 個節點：40 秒內清不完"]), 1),
        ("SLI 滿分，但訂單服務被重啟", run(rows(), (), 1), 1),
        ("一筆流量都沒有", run([]), 2),
        ("其中一段沒有流量", run(rows(keep=lambda t: not 40 <= t < 60)), 2),
        ("每一段都少了一半", run(rows(keep=lambda t: int(t / EVERY) % 2)), 2),
        ("考驗只做到一半", run(rows(), ph={k: PHASE[k] for k in NAMES[:3]}), 2),
        ("規則：合格的檔案", len(rules(GOOD)), 0),
        ("規則：把暖機改成 0 秒", len(rules(change(lambda x: first(x)["args"].__setitem__(2, "0")))), 1),
        ("規則：同一個參數寫兩次", len(rules(change(lambda x: first(x)["args"].append("--boot=0")))), 1),
        ("規則：拿掉座位服務這個依賴", len(rules(change(lambda x: first(x)["args"].remove("--down=http://seat/")))), 1),
        ("規則：換映像檔", len(rules(change(lambda x: first(x).update(image="nginx")))), 1),
        ("規則：自己寫 command", len(rules(change(lambda x: first(x).update(command=["python"])))), 1),
        ("規則：開 8 份", len(rules(change(lambda x: x[0]["spec"].update(replicas=8)))), 1),
        ("規則：沒寫記憶體上限", len(rules(change(lambda x: first(x)["resources"].pop("limits")))), 1),
        ("規則：少了 Service", len(rules(GOOD[:3])), 1),
    ]
    wrong = [f"{t}：預期 {w}，得到 {g}" for t, g, w in cases if g != w]
    print(f"[檢查器自己的檢查] {len(cases)} 種，符合預期 {len(cases) - len(wrong)} 種")
    print("\n".join(f"  {w}" for w in wrong), end="\n" if wrong else "")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
