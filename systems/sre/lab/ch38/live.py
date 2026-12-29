"""真的叢集：探針問錯問題會怎樣，關機時怎麼不丟請求。先 bash cluster/up.sh sre-ch38。"""
import json
import sys
import time
from pathlib import Path

from ch02.text import pad
from ch36.kc import Kube, until

K = Kube(sys.argv[1] if len(sys.argv) > 1 else "sre-ch38")
POLITE = Path(__file__).with_name("polite.py").read_text(encoding="utf-8")


def http(path, every, fails, timeout=1):
    return {"httpGet": {"path": path, "port": 8080}, "periodSeconds": every, "failureThreshold": fails, "timeoutSeconds": timeout}


def app(name, replicas=2, args=(), live=None, ready=None, startup=None, grace=30, prestop=0, polite=None):
    """一組 Deployment＋Service；更新時先開好全部的新 Pod 再收舊的（省時間）。探針沒給就不設。polite 給 (多接幾秒, 每筆毫秒) 就改跑 polite.py。"""
    c = {"name": "c", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never"}
    if polite:
        c["command"] = ["python", "-c", POLITE, name, *map(str, polite)]
    else:
        c["args"] = ["--name", name, "--workers", "32", "--work-ms", "20", *map(str, args)]
    for k, v in (("livenessProbe", live), ("readinessProbe", ready), ("startupProbe", startup)):
        if v:
            c[k] = v
    if prestop:
        c["lifecycle"] = {"preStop": {"sleep": {"seconds": prestop}}}
    lab = {"app": name}
    return [{"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": name}, "spec": {
                "replicas": replicas, "strategy": {"rollingUpdate": {"maxSurge": "100%", "maxUnavailable": 0}}, "selector": {"matchLabels": lab}, "template": {"metadata": {"labels": lab}, "spec": {
                    "terminationGracePeriodSeconds": grace, "containers": [c]}}}},
            {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name},
             "spec": {"selector": lab, "ports": [{"port": 80, "targetPort": 8080}]}}]


def create(*groups):
    K.apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": [x for g in groups for x in g]}))


def remove(*names, pods=()):
    for kind in ("deploy", "svc"):
        K.k("delete", kind, *names, "--wait=false")
    if pods:
        K.k("delete", "pod", *pods, "--wait=false")


BOOTS = (("boot-a", "只有「活著嗎」，只給 6 秒"), ("boot-b", "加上「啟動完了嗎」，最多等 30 秒"))


def slow_boot_start():
    """啟動要 15 秒，活著的檢查 2 秒一次、錯 3 次就重啟（＝只給 6 秒）。"""
    live, ready = http("/healthz", 2, 3), http("/readyz", 1, 1)
    create(app("boot-a", 1, ["--boot", 15], live, ready, grace=1),
           app("boot-b", 1, ["--boot", 15], live, ready, http("/healthz", 1, 30), grace=1))
    return time.monotonic()


def slow_boot_end(t0):
    time.sleep(max(0, 40 - (time.monotonic() - t0)))
    print("[啟動要 15 秒的服務] 過了 40 秒")
    for n, text in BOOTS:
        print(f"  {pad(text, 36)}重啟 {K.restarts(n)} 次　能接客：{'是' if K.ready(n) else '否'}")
    remove(*(b[0] for b in BOOTS))


WAYS = (("shallow", "/healthz", "/readyz", "兩個都只看自己"),
        ("live-deep", "/", "/readyz", "「活著嗎」去問座位服務"),
        ("ready-deep", "/healthz", "/", "「能接客嗎」去問座位服務"))


def wrong_question(slow=30):
    """三組訂單服務共用一個座位服務，讓座位服務變慢，看哪一組被自己的檢查拖下水。"""
    down = ["--down", "http://seat/", "--down-timeout", 1, "--boot", 3]
    create(app("seat", 1, ["--workers", 64, "--queue", 500], ready=http("/readyz", 1, 1)))
    K.rollout("seat")
    create(*(app(n, 3, down, http(l, 2, 3, 2), http(r, 2, 2, 2), http("/healthz", 1, 30), grace=1) for n, l, r, _ in WAYS))
    for n, *_ in WAYS:
        K.rollout(n)
    ping = K.pinger([f"http://{n}{p}" for n, *_ in WAYS for p in ("/", "/healthz")], every=0.25)
    time.sleep(3)
    seat = K.names("seat")[0]
    K.fault(seat, "extra_ms=1500")
    time.sleep(10)
    a = K.now()
    time.sleep(slow - 10)
    b = K.now()
    K.fault(seat, "extra_ms=0")
    until(lambda: all(len(K.ready(n)) == 3 for n, *_ in WAYS), 90)
    print(f"[座位服務變慢 {slow} 秒] 三組訂單服務各 3 個 Pod，差別只在檢查問了什麼")
    print("  " + pad("", 28) + "買票成功　不需要座位的那一頁　訂單服務重啟")
    for i, (n, _, _, text) in enumerate(WAYS):
        sale, page = (ok / tot for ok, tot in (K.rate(ping, a, b, 2 * i + j) for j in (0, 1)))
        print(f"  {pad(text, 28)}{sale:>6.0%}　{page:>16.0%}　　　　　　{K.restarts(n):>2} 次")
    remove("seat", *(w[0] for w in WAYS), pods=[ping])


STOPS = (("now", "收到通知就停", dict(args=["--work-ms", 50])),
         ("wait", "程式多接 5 秒再停", dict(args=["--work-ms", 50, "--drain", 5])),
         ("hook", "程式不改，preStop 等 5 秒", dict(args=["--work-ms", 50], prestop=5)),
         ("polite", "多接 5 秒，並請對方換連線", dict(polite=(5, 50))))


def rolling(rounds=3):
    """更新時掉幾筆。每秒 25 筆，一種每次新連線，一種一直沿用連線。"""
    names = [n for n, *_ in STOPS]
    create(*(app(n, 3, ready=http("/readyz", 1, 2, 2), **kw) for n, _, kw in STOPS))
    for n in names:
        K.rollout(n)
    fresh = K.pinger([f"http://{n}/" for n in names], name="fresh", every=0.04)
    keeps = [K.pinger([f"http://{n}/"], name=f"keep-{n}", every=0.04, script="ch38/keep.py") for n in names]
    lost = {n: ([], []) for n in names}
    for _ in range(rounds):
        a = K.now()
        K.k("rollout", "restart", *(f"deploy/{n}" for n in names))
        for n in names:
            K.rollout(n)
        time.sleep(7)                                  # 最後一批舊的也走完
        b = K.now()
        time.sleep(2)
        for i, n in enumerate(names):
            for j, (ok, tot) in enumerate((K.rate(fresh, a, b, i), K.rate(keeps[i], a, b))):
                lost[n][j].append(tot - ok)
    print(f"[更新 {rounds} 次] 每次換掉 3 個 Pod，每秒各 25 筆；三次各掉幾筆")
    print("  " + pad("", 28) + pad("每次都開新連線", 20) + "一直沿用舊連線")
    for n, text, _ in STOPS:
        x, y = ("、".join(map(str, v)) for v in lost[n])
        print("  " + pad(text, 28) + pad(x, 20) + y)
    remove(*names, pods=[fresh, *keeps])


def long_job():
    """一筆要做 8 秒的工作做到一半，Pod 被通知關機。"""
    cases = (("job-a", "多接 5 秒就走", 30, dict(args=["--drain", 5])),
             ("job-b", "等手上做完，寬限只給 5 秒", 5, dict(polite=(1, 20))),
             ("job-c", "等手上做完，寬限 30 秒", 30, dict(polite=(1, 20))))
    create(*(app(n, 1, ready=http("/readyz", 1, 1), grace=g, **kw) for n, _, g, kw in cases))
    for n, *_ in cases:
        K.rollout(n)
    pods = [K.names(n)[0] for n, *_ in cases]
    ips = [K.pods(n)[0]["status"]["podIP"] for n, *_ in cases]
    for p in pods:
        K.fault(p, "extra_ms=8000")
    code = ("import sys, threading; from srelab.svc import get\n"
            "def go(i, u): print(i, get(u, 20)[0], flush=True)\n"
            "[threading.Thread(target=go, args=(i, f'http://{u}:8080/')).start() for i, u in enumerate(sys.argv[1:])]")
    K.apply(json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "asker"}, "spec": {"restartPolicy": "Never",
            "containers": [{"name": "c", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never", "command": ["python", "-c", code, *ips]}]}}))
    until(lambda: K.obj("pod", "asker")["status"]["phase"] == "Running", 20)
    time.sleep(1)
    K.k("delete", "pod", *pods, "--wait=false")
    until(lambda: K.obj("pod", "asker")["status"]["phase"] == "Succeeded", 40)
    got = dict(ln.split() for ln in K.k("logs", "asker").splitlines())
    print("[一筆要做 8 秒的工作] 開始 1 秒後，Pod 收到關機通知")
    for i, (_, text, *_) in enumerate(cases):
        print(f"  {pad(text, 28)}{'做完了' if got[str(i)] == '200' else '做到一半斷掉'}")
    remove(*(c[0] for c in cases), pods=["asker"])


if __name__ == "__main__":
    t = slow_boot_start()
    wrong_question()
    slow_boot_end(t)
    rolling()
    long_job()
