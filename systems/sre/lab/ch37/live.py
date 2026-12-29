"""真的叢集：請求與限制各自在什麼時候起作用。先 bash cluster/up.sh sre-ch37。"""
import json
import re
import sys
import time

from ch02.text import pad
from ch36.kc import Kube, sh, until

K = Kube(sys.argv[1] if len(sys.argv) > 1 else "sre-ch37")
NODE = f"{K.name}-worker"


def pod(name, req=None, lim=None, node=NODE, cmd=None, args=("--workers", "4", "--work-ms", "5")):
    """一個單獨的 Pod。cmd 有給就跑那段 Python，沒有就跑小服務。"""
    c = {"name": "c", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never",
         "resources": {k: v for k, v in (("requests", req), ("limits", lim)) if v}}
    if cmd:
        c["command"] = ["python", "-c", cmd]
    else:
        c["args"] = ["--name", name, *args]
        c["readinessProbe"] = {"httpGet": {"path": "/readyz", "port": 8080}, "periodSeconds": 1}
    spec = {"terminationGracePeriodSeconds": 0, "restartPolicy": "Never" if cmd else "Always", "containers": [c]}
    if node:
        spec["nodeName"] = node
    return {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "labels": {"app": name}}, "spec": spec}


def create(*items):
    K.apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": list(items)}))


def ready(*names):
    K.k("wait", *(f"pod/{n}" for n in names), "--for=condition=Ready", "--timeout=40s")


def drop(*names):
    """刪掉但不等它收完。每個實驗的 Pod 名稱都不同，不會撞到。"""
    K.k("delete", "pod", *names, "--wait=false")


def service(name):
    return {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name},
            "spec": {"selector": {"app": name}, "ports": [{"port": 80, "targetPort": 8080}]}}


def cat(name, *files):
    return [K.k("exec", name, "--", "cat", f) for f in files]


def classes():
    print("[三種寫法，三種待遇] 從容器裡讀到的核心設定")
    cases = [("safe", dict(cpu="200m", memory="128Mi"), dict(cpu="200m", memory="128Mi"), "請求＝限制"),
             ("burst", dict(cpu="100m", memory="64Mi"), dict(memory="128Mi"), "請求＜限制"),
             ("bare", None, None, "什麼都沒寫")]
    create(*(pod(n, r, l) for n, r, l, _ in cases))
    ready(*(c[0] for c in cases))
    print("  " + "".join(pad(h, w) for h, w in (("寫法", 14), ("類別", 14), ("CPU 上限", 24), ("記憶體上限", 14), ("記憶體用盡時的排名分數", 0))))
    for n, _, _, text in cases:
        cls = K.k("get", "pod", n, "-o", "jsonpath={.status.qosClass}")
        cmax, mmax, adj = cat(n, "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max", "/proc/1/oom_score_adj")
        q, p = cmax.split()
        cmax = "沒有" if q == "max" else f"每 {int(p) // 1000} 毫秒 {int(q) // 1000} 毫秒"
        mmax = "沒有" if mmax == "max" else f"{int(mmax) >> 20} MiB"
        print("  " + pad(text, 14) + pad(cls, 14) + pad(cmax, 24) + pad(mmax, 14) + adj)
    drop(*(c[0] for c in cases))


def pending():
    print("[放不下] 事件裡的原話")
    create(pod("huge", dict(cpu="64"), node=None))
    say = lambda name: next((c["message"] for c in K.obj("pod", name)["status"].get("conditions", []) if c.get("reason") == "Unschedulable"), "")
    until(lambda: say("huge"), 20)
    print(f"  要 64 顆 CPU：{say('huge').split(' preemption')[0]}")
    drop("huge")
    names = [f"roomy-{i}" for i in range(6)]
    create(*(pod(n, dict(cpu="1500m"), node=None) for n in names))
    until(lambda: sum(p["status"]["phase"] == "Running" for p in K.obj("pods")["items"] if p["metadata"]["name"] in names) >= 4, 30)
    time.sleep(2)
    ps = {p["metadata"]["name"]: p for p in K.obj("pods")["items"] if p["metadata"]["name"] in names}
    run = [p for p in ps.values() if p["spec"].get("nodeName")]
    used = [busy(n) for n in sorted({p["spec"]["nodeName"] for p in run})]
    print(f"  6 個各要 1.5 顆，兩台工作節點各 4 顆：放進 {len(run)} 個，{6 - len(run)} 個在等")
    print(f"  這時節點上所有 Pod 真正用掉的 CPU：每台不到 {max(1, round(max(used) * 100 + 0.5))}%")
    drop(*names)


def busy(node, seconds=2):
    path = sh("docker", "exec", node, "sh", "-c", "find /sys/fs/cgroup -maxdepth 4 -type d -name '*kubepods.slice' | head -1").stdout.strip()
    read = lambda: int(re.search(r"usage_usec (\d+)", sh("docker", "exec", node, "cat", f"{path}/cpu.stat").stdout)[1])
    a = read()
    time.sleep(seconds)
    return (read() - a) / 1e6 / seconds / 4


def oom():
    print("[記憶體超過上限] 兩個服務都忽然多吃 200 MB")
    lim, free = pod("capped", dict(memory="48Mi"), dict(memory="128Mi")), pod("open", dict(memory="48Mi"))
    create(lim, free, service("capped"), service("open"))
    ready("capped", "open")
    ping = K.pinger(["http://capped/", "http://open/"], node=f"{K.name}-worker2")
    time.sleep(1)
    a = K.now()
    for n in ("capped", "open"):
        K.try_k("exec", n, "--", "python", "-c", "from srelab.svc import get; get('http://127.0.0.1:8080/fault?mem_mb=200', method='POST')")
    until(lambda: K.restarts("capped") == 1 and K.ready("capped"), 40)
    time.sleep(2)
    b = K.now()
    last = K.pods("capped")[0]["status"]["containerStatuses"][0]["lastState"]["terminated"]
    for i, (n, text) in enumerate((("capped", "上限 128 MiB"), ("open", "沒有上限"))):
        ok, tot = K.rate(ping, a, b, i)
        why = f"{last['reason']}，結束碼 {last['exitCode']}" if n == "capped" else "還在跑，用的是別人的空間"
        print(f"  {pad(text, 14)}重啟 {K.restarts(n)} 次　{pad(why, 30)}失敗 {'有' if ok < tot else '沒有'}")
    drop("capped", "open", ping)


def throttle():
    print("[CPU 超過上限] 每筆要算 50 毫秒，每秒只來 2 筆，平均只用 0.1 顆")
    cases = (("tight", dict(cpu="100m"), dict(cpu="200m"), "上限 0.2 顆"), ("loose", dict(cpu="100m"), None, "沒有上限"))
    create(*(pod(n, r, l) for n, r, l, _ in cases), *(service(n) for n, *_ in cases))
    ready("tight", "loose")
    for n, _, _, text in cases:
        K.fault(n, "burn_ms=50")
        stat = lambda: dict(ln.split() for ln in cat(n, "/sys/fs/cgroup/cpu.stat")[0].splitlines())
        s0 = stat()
        out = load(f"http://{n}/", 2, 8, 8)
        s1 = stat()
        d = {k: int(s1[k]) - int(s0[k]) for k in s1}
        hit = f"{d['nr_throttled'] / d['nr_periods']:.0%} 的時間格被按住" if d["nr_periods"] else "沒有被按住"
        print(f"  {pad(text, 14)}這段時間平均用 {d['usage_usec'] / 1e6 / 8:.2f} 顆　中位數 {float(out['p50_ms']):>4.0f} 毫秒　成功 {out['ok']}/{out['sent']}　{hit}")
    drop("tight", "loose")


def load(url, rate, seconds, conns=16, name="load"):
    out = K.k("run", name, "--rm", "-i", "--restart=Never", "--image=kaiyan/svc:v1", "--image-pull-policy=Never", "--quiet",
              "--command", "--", "python", "-m", "srelab.load", "--url", url, "--rate", str(rate), "--seconds", str(seconds),
              "--conns", str(conns), timeout=seconds + 40)
    return dict(ln.split() for ln in out.splitlines() if len(ln.split()) == 2)


BURN = """
import os, time
os.sched_setaffinity(0, {0})
while time.time() < %f: time.sleep(0.01)
c, end = time.process_time(), time.time() + 6
while time.time() < end: pass
print(time.process_time() - c)
"""


def shares():
    print("[擠在一起時] 三個 Pod 搶同一顆 CPU 六秒，都沒有設上限")
    at = K.now() + 6
    cases = (("s0", None, "沒寫請求"), ("s1", dict(cpu="100m"), "請求 0.1 顆"), ("s3", dict(cpu="300m"), "請求 0.3 顆"))
    create(*(pod(n, r, cmd=BURN % at) for n, r, _ in cases))
    until(lambda: all(p["status"]["phase"] == "Succeeded" for p in K.obj("pods")["items"] if p["metadata"]["name"] in ("s0", "s1", "s3")), 40)
    got = {n: float(K.k("logs", n)) for n, *_ in cases}
    for n, _, text in cases:
        print(f"  {pad(text, 14)}分到 {got[n] / sum(got.values()):>4.0%}")
    drop("s0", "s1", "s3")


if __name__ == "__main__":
    classes(), pending(), oom(), throttle(), shares()
