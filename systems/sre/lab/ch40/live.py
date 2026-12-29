"""真的叢集：排空節點、PDB 管什麼不管什麼、優先級搶占、節點忽然消失。先 bash cluster/up.sh sre-ch40。

最後一段會用 docker kill 關掉一個工作節點，只在自己建的練習叢集上做；跑完要重建叢集才能再跑一次。
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from ch02.text import pad
from ch36.kc import Kube, is_ready, sh, until

K = Kube(sys.argv[1] if len(sys.argv) > 1 else "sre-ch40")
W1, W2 = f"{K.name}-worker", f"{K.name}-worker2"
BOOT = 6                                               # 新的一份要幾秒才能接客


def app(name, replicas=2, spread=None, pdb=None, args=(), cpu="50m", priority=None, stay=None, boot=BOOT):
    """Deployment＋Service，可加分散規則與 PDB。spread 是 topologySpreadConstraints 要補的欄位；stay 是節點失聯後願意等幾秒。"""
    lab = {"app": name}
    spec = {"terminationGracePeriodSeconds": 10, "containers": [{
        "name": "c", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never",
        "args": ["--name", name, "--workers", "16", "--drain", "3", "--boot", str(boot), *map(str, args)],
        "readinessProbe": {"httpGet": {"path": "/readyz", "port": 8080}, "periodSeconds": 1, "failureThreshold": 2},
        "resources": {"requests": {"cpu": cpu, "memory": "48Mi"}, "limits": {"memory": "128Mi"}}}]}
    if spread is not None:
        spec["topologySpreadConstraints"] = [{"maxSkew": 1, "topologyKey": "kubernetes.io/hostname", "whenUnsatisfiable": "DoNotSchedule",
                                              "labelSelector": {"matchLabels": lab}, **spread}]
    if priority:
        spec["priorityClassName"] = priority
    if stay is not None:
        spec["tolerations"] = [{"key": f"node.kubernetes.io/{k}", "operator": "Exists", "effect": "NoExecute", "tolerationSeconds": stay}
                               for k in ("unreachable", "not-ready")]
    out = [{"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": name}, "spec": {
                "replicas": replicas, "strategy": {"rollingUpdate": {"maxSurge": 1, "maxUnavailable": 0}},
                "selector": {"matchLabels": lab}, "template": {"metadata": {"labels": lab}, "spec": spec}}},
           {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name},
            "spec": {"selector": lab, "ports": [{"port": 80, "targetPort": 8080}]}}]
    if pdb:
        out.append({"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": {"name": name},
                    "spec": {"selector": {"matchLabels": lab}, **pdb}})
    return out


def create(*groups):
    K.apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": [x for g in groups for x in g]}))


def remove(*names, pods=()):
    K.k("delete", "deploy,svc,pdb", *names, "--ignore-not-found", "--wait=false")
    if pods:
        K.k("delete", "pod", *pods, "--wait=false")


def where(name):
    """這個服務的 Pod 各在哪個節點；沒地方放的寫「等」。"""
    short = {W1: "一", W2: "二"}
    return "".join(sorted(short.get(p["spec"].get("nodeName"), "等") for p in K.pods(name)))


def drain(node, *extra, timeout=60):
    t = time.monotonic()
    code, out = K.try_k("drain", node, "--ignore-daemonsets", f"--timeout={timeout}s", *extra, timeout=timeout + 15)
    return code, out, time.monotonic() - t


def longest_gap(ping, a, b, col):
    """連續失敗最久幾秒。"""
    rows = [ln.split() for ln in K.k("logs", ping).splitlines()]
    xs = [(float(r[0]), r[1 + col] == "200") for r in rows if a <= float(r[0]) < b]
    assert xs, "這段時間沒有任何請求，沒有量到"
    worst, start = 0.0, None
    for t, ok in xs:
        if ok:
            start = None
        else:
            start = t if start is None else start
            worst = max(worst, t - start)
    return worst


TURNS = (("bare", "什麼都沒設", dict()),
         ("pdb", "只有 PDB（最多少 1 份）", dict(pdb={"maxUnavailable": 1})),
         ("spread", "只有分散規則", dict(spread={})),
         ("both", "分散規則＋PDB", dict(spread={"nodeTaintsPolicy": "Honor"}, pdb={"maxUnavailable": 1})))


ALONE = (("one", "直接排空"), ("ahead", "先標記節點不收，重新部署一次，再排空"))


def take_turns():
    """兩個節點輪流維護：排空第一個、做完放回來，再排空第二個。旁邊放兩個只有一份的服務對照。"""
    names, alone = [n for n, *_ in TURNS], [n for n, _ in ALONE]
    K.k("cordon", W2)                                  # 只有一份的先固定在第一個節點，兩組才公平
    create(*(app(n, 1) for n in alone))
    until(lambda: all(where(n) == "一" for n in alone), 20)
    K.k("uncordon", W2)
    create(*(app(n, **kw) for n, _, kw in TURNS))
    for n in names + alone:
        K.rollout(n)
    ping = K.pinger([f"http://{n}/" for n in names + alone], every=0.15, node=K.control)
    spots = {n: [where(n)] for n in names}
    a = K.now()
    for node in (W1, W2):
        K.k("cordon", node)
        K.k("rollout", "restart", "deploy/ahead")      # maxSurge 1、maxUnavailable 0：先開新的，再收舊的
        drain(node, "--pod-selector=app!=ahead")       # 其他服務不等它，直接排空
        K.rollout("ahead")
        code, out, _ = drain(node)
        assert code == 0, out
        time.sleep(1)
        for n in names:
            spots[n].append(where(n))
        K.k("uncordon", node)
        for n in names:
            until(lambda: len(K.ready(n)) == 2, 60)
        K.rollout("one")
    time.sleep(1)
    b = K.now()
    time.sleep(2)
    cols = names + alone

    def line(n):
        ok, tot = K.rate(ping, a, b, cols.index(n))
        return f"{pad(f'{tot - ok}/{tot}', 10)}{longest_gap(ping, a, b, cols.index(n)):.0f} 秒"

    print(f"[兩個節點輪流維護] 每組 2 份，新的一份要 {BOOT} 秒才能接客")
    print("  " + pad("", 26) + "一開始　排空第一個後　排空第二個後　失敗　　　最久連續中斷")
    for n, text, _ in TURNS:
        s = spots[n]
        print(f"  {pad(text, 26)}{s[0]}　　{s[1]}　　　　　{s[2]}　　　　　{line(n)}")
    print("[同一次維護，只有一份的服務] 搬了兩次")
    print("  " + pad("", 40) + "失敗　　　最久連續中斷")
    for n, text in ALONE:
        print(f"  {pad(text, 40)}{line(n)}")
    remove(*cols, pods=[ping])


def evict(pod):
    """不經過 kubectl drain，直接打驅逐 API。"""
    body = json.dumps({"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": pod, "namespace": "default"}})
    return K.try_k("create", "--raw", f"/api/v1/namespaces/default/pods/{pod}/eviction", "-f", "-", input=body)


def stuck():
    """PDB 設錯的兩種卡法，以及 PDB 擋不住的事。"""
    create(app("equal", pdb={"minAvailable": 2}, boot=0),
           app("sick", pdb={"minAvailable": 1}, boot=600),
           app("sick-ok", pdb={"minAvailable": 1, "unhealthyPodEvictionPolicy": "AlwaysAllow"}, boot=600))
    K.rollout("equal")
    until(lambda: all(p["status"]["phase"] == "Running" for n in ("sick", "sick-ok") for p in K.pods(n)), 30)
    cases = (("equal", "PDB 等於份數（2 份、至少 2 份）"), ("sick", "本來就起不來，PDB 至少 1 份"), ("sick-ok", "同上，加 AlwaysAllow"))
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(lambda c: drain(W1, f"--pod-selector=app={c[0]}", timeout=12), cases))
    print("[排空卡住] 每一種最多等 12 秒")
    for (n, text), (code, out, _) in zip(cases, got):
        left = K.obj("pdb", n)["status"]["disruptionsAllowed"]
        print(f"  {pad(text, 34)}可以請走 {left} 份　{'排空完成' if code == 0 else f'卡住，結束碼 {code}'}")
    said = next(ln for ln in got[0][1].splitlines() if "Cannot evict" in ln)
    print("  卡住時的原話：" + said[said.index("(will retry"):])
    K.k("uncordon", W1)

    print("[同一條 PDB，兩種請走的方法] 2 份、至少 2 份")
    pod = K.names("equal")[0]
    print(f"  驅逐 API                {'放行' if evict(pod)[0] == 0 else '拒絕（TooManyRequests）'}")
    K.k("delete", "pod", *K.names("equal"), "--wait=false")
    time.sleep(1)
    print(f"  kubectl delete pod      放行，兩份一起刪，就緒剩 {len(K.ready('equal'))} 份")
    until(lambda: len(K.ready("equal")) == 2, 30)
    remove("equal", "sick", "sick-ok")


def preempt():
    """高優先級的 Pod 放不下時，會把低優先級的請走，PDB 只是參考。"""
    for name, value in (("batch", 100), ("sale", 1000)):
        K.apply(json.dumps({"apiVersion": "scheduling.k8s.io/v1", "kind": "PriorityClass", "metadata": {"name": f"kaiyan-{name}"}, "value": value}))
    create(app("report", 2, pdb={"minAvailable": 2}, cpu="2500m", priority="kaiyan-batch", boot=0))
    K.rollout("report")
    before = set(K.names("report"))
    create(app("seat", 1, cpu="2500m", priority="kaiyan-sale", boot=0))
    K.rollout("seat")
    print("[優先級] 報表 2 份、PDB 至少 2 份，把節點訂滿；再放一個優先級較高的座位服務")
    print(f"  座位服務：就緒 {len(K.ready('seat'))} 份　報表：就緒 {len(K.ready('report'))} 份，被請走 {len(before - set(K.names('report')))} 份，{where('report').count('等')} 份沒地方放")
    remove("report", "seat")


def crash():
    """節點忽然消失：多久被發現、多久搬走。"""
    cases = (("five", "預設，失聯後再等", None), ("ten", "改過，失聯後再等", 10))
    create(*(app(n, spread={}, pdb={"maxUnavailable": 1}, stay=s, boot=2) for n, _, s in cases))
    for n, *_ in cases:
        K.rollout(n)
    lost = {n: next(p["metadata"]["name"] for p in K.pods(n) if p["spec"]["nodeName"] == W2) for n, *_ in cases}
    waits = {n: K.obj("pod", lost[n])["spec"]["tolerations"][0]["tolerationSeconds"] for n, *_ in cases}
    ping = K.pinger([f"http://{n}/" for n, *_ in cases], name="crash", every=0.2, node=K.control)
    time.sleep(3)
    a = K.now()
    t0 = time.monotonic()
    sh("docker", "kill", W2)
    ready = lambda: next(is_ready(n) for n in K.obj("nodes")["items"] if n["metadata"]["name"] == W2)
    time.sleep(10)
    early = "Ready" if ready() else "NotReady"
    until(lambda: not ready(), 90, 0.5)
    seen, c = time.monotonic() - t0, K.now()
    until(lambda: all(len(K.ready(n)) == 1 for n, *_ in cases), 20, 0.5)
    time.sleep(5)                                      # 名單更新到每個節點還要一兩秒
    d = K.now()
    until(lambda: lost["ten"] not in K.names("ten"), 60, 0.5)
    moved = time.monotonic() - t0
    time.sleep(5)
    e = K.now()
    time.sleep(3)
    print("[節點忽然斷電] 兩組服務各 2 份，分在兩個節點，都有 PDB（最多少 1 份）")
    print(f"  斷電 10 秒後，叢集說這個節點：{early}")
    print(f"  叢集承認它不見了：約 {round(seen / 10) * 10} 秒")
    for i, (n, text, _) in enumerate(cases):
        (x, m), (y, k) = K.rate(ping, a, c, i), K.rate(ping, d, e, i)
        now = "還算在帳上，沒有補" if lost[n] in K.names(n) else f"放棄，另外開一份（{where(n)}）"
        print(f"  {pad(f'{text} {waits[n]} 秒', 28)}承認之前成功 {x / m:>4.0%}　承認 5 秒後 {y / k:>4.0%}　斷電後 {round(moved / 10) * 10} 秒：{now}")


if __name__ == "__main__":
    for part in (take_turns, stuck, preempt, crash):
        part()
