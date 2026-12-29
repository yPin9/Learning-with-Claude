"""練習 F 的檢查器：把部署檔放上叢集，一邊打流量，一邊發布、排空、讓座位服務變慢，最後算 SLI。

    uv run python practice-f/check.py 檔案.yaml [檔案.yaml …] [--cluster sre-practice-f]

給好幾份時，每一份放在自己的命名空間，同時接受同樣的考驗（最多 5 份）。先 bash cluster/up.sh sre-practice-f。
結束碼：0 全部通過、1 有問題、2 沒有量到（不算通過）。
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch02.text import pad                                               # noqa: E402
from ch36.kc import Kube                                             # noqa: E402
from judge import EVERY, judge, rules                                   # noqa: E402

DRAIN, ROLL = 40, 60                                                    # 每個節點、每次發布最多等幾秒
SLOW = 2500                                                             # 變慢的座位服務每筆多花幾毫秒；流量那一頭等 2 秒就放棄
KEEP = ("apiVersion", "kind", "metadata", "spec", "data")


class Space(Kube):
    """同一座叢集裡的一個命名空間。"""
    def __init__(self, name, ns):
        super().__init__(name)
        self.ns = ns

    def k(self, *a, **kw):
        return super().k("-n", self.ns, *a, **kw)

    def try_k(self, *a, **kw):
        return super().try_k("-n", self.ns, *a, **kw)


def load(sp, path):
    """讓叢集自己讀這份檔案（不會真的建立），回傳物件清單；讀不懂就回傳原因。"""
    code, out = sp.try_k("apply", "--dry-run=server", "-o", "json", "-f", str(path))
    if code:
        return None, out
    got = json.loads(out[out.index("{"):])
    items = got["items"] if got["kind"] == "List" else [got]
    return [{k: x[k] for k in KEEP if k in x} for x in items], None


def place(sp, items):
    """替每個 Pod 加一個標籤，排空時才能一份一份算；其他照原樣。"""
    for x in items:
        x["metadata"] = {"name": x["metadata"]["name"], "labels": x["metadata"].get("labels", {})}
        if x["kind"] == "Deployment":
            x["spec"]["template"]["metadata"].setdefault("labels", {})["trial"] = sp.ns
        if x["kind"] == "Service":
            for f in ("clusterIP", "clusterIPs"):
                x["spec"].pop(f, None)
    sp.apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": items}))


def settled(sp):
    """訂單與座位都補滿、都就緒了嗎。"""
    return all(d["status"].get("availableReplicas", 0) == d["spec"]["replicas"] for d in sp.obj("deploy")["items"])


def wait_settled(spaces, sec):
    t = time.monotonic()
    while time.monotonic() - t < sec and not all(settled(s) for s in spaces):
        time.sleep(0.5)


def slow(spaces, ms, only_first):
    """讓座位服務變慢。只挑一份，或全部。"""
    jobs = [(sp, p) for sp in spaces for p in (sp.names("seat")[:1] if only_first else sp.names("seat"))]
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda j: j[0].fault(j[1], f"extra_ms={ms}"), jobs))


def trial(K, spaces):
    """三件事輪流來一遍。回傳 (每一段的起訖, 每份的事件結果, 流量紀錄)。"""
    nodes = [n["metadata"]["name"] for n in K.obj("nodes")["items"] if n["metadata"]["name"] != K.control]
    got = {sp.ns: {"events": [], "restarts": 0} for sp in spaces}
    pool, phase = ThreadPoolExecutor(5), {}
    ping = K.pinger([u for sp in spaces for u in (f"http://order.{sp.ns}/", f"http://order.{sp.ns}/healthz")], name="load", every=EVERY, node=K.control)

    a = K.now()
    time.sleep(4)
    phase["平常"] = (a, a := K.now())

    def roll(sp):
        sp.k("set", "env", "deploy/order", "VERSION=2")
        return sp.try_k("rollout", "status", "deploy/order", f"--timeout={ROLL}s", timeout=ROLL + 10)[0]
    for sp, code in zip(spaces, pool.map(roll, spaces)):
        if code:
            got[sp.ns]["events"].append(f"發布：{ROLL} 秒內沒有換完")
    time.sleep(6)
    phase["發布新版"] = (a, a := K.now())

    def drain(sp, node):
        return K.try_k("drain", node, "--ignore-daemonsets", f"--pod-selector=trial={sp.ns}", f"--timeout={DRAIN}s", timeout=DRAIN + 10)
    for i, node in enumerate(nodes, 1):
        for sp, (code, out) in zip(spaces, pool.map(lambda s: drain(s, node), spaces)):
            if code:
                why = "被 PDB 擋住" if "disruption budget" in out else out.splitlines()[-1][:200]
                got[sp.ns]["events"].append(f"排空第 {i} 個節點：{DRAIN} 秒內清不完（{why}）")
        K.k("uncordon", node)
        wait_settled(spaces, 25)
        time.sleep(1)
    time.sleep(3)
    phase["輪流排空兩個節點"] = (a, a := K.now())

    slow(spaces, SLOW, True)
    time.sleep(15)
    slow(spaces, 0, False)
    time.sleep(3)
    phase["一份座位服務變慢"] = (a, a := K.now())

    before = {sp.ns: sp.restarts("order") for sp in spaces}
    slow(spaces, SLOW, False)
    time.sleep(16)
    slow(spaces, 0, False)
    wait_settled(spaces, 10)
    time.sleep(1)
    phase["座位服務全部變慢"] = (a, K.now())
    for sp in spaces:
        got[sp.ns]["restarts"] = sp.restarts("order") - before[sp.ns]
        if not settled(sp):
            got[sp.ns]["events"].append("全部結束 10 秒後，還有 Pod 沒有回來")
    time.sleep(3)
    rows = [ln.split() for ln in K.k("logs", ping, timeout=60).splitlines()]
    return phase, got, [(float(r[0]), r[1:]) for r in rows if len(r) == 1 + 2 * len(spaces)]


def main():
    p = argparse.ArgumentParser(description="練習 F 的檢查器")
    p.add_argument("files", nargs="+")
    p.add_argument("--cluster", default="sre-practice-f")
    a = p.parse_args()
    if len(a.files) > 5:
        p.error("一次最多 5 份，再多流量會壓垮叢集，量到的就不是你的設定")
    K = Kube(a.cluster)
    if K.try_k("get", "nodes")[0]:
        print(f"連不上叢集 {a.cluster}。先執行 bash cluster/up.sh {a.cluster}", file=sys.stderr)
        return 2
    spaces, name, bad = [], {}, {}
    for i, f in enumerate(a.files):
        sp = Space(a.cluster, f"trial-{i}")
        name[sp.ns] = f
        K.try_k("delete", "ns", sp.ns, "--ignore-not-found", "--timeout=60s", timeout=70)
        K.k("create", "ns", sp.ns)
        items, why = load(sp, f)
        bad[sp.ns] = [f"叢集讀不懂這份檔案：{why[:200]}"] if why else rules(items)
        if not bad[sp.ns]:
            place(sp, items)
            spaces.append(sp)
    K.try_k("delete", "pod", "load", "--ignore-not-found", "--grace-period=0", timeout=30)
    wait_settled(spaces, 60)
    for sp in list(spaces):
        if not settled(sp):
            bad[sp.ns] = ["60 秒內起不來，後面沒有測"]
            spaces.remove(sp)
    phase, got, rows = trial(K, spaces) if spaces else ({}, {}, [])
    worst = 0
    for ns, f in name.items():
        if bad[ns]:
            code, lines = 1, bad[ns]
        else:
            i = [s.ns for s in spaces].index(ns)
            code, lines = judge(phase, [(t, c[2 * i] == "200", c[2 * i + 1] == "200") for t, c in rows], **got[ns])
        print(f"{ {0: 'PASS', 1: 'FAIL', 2: '沒有量到'}[code]}　{f}")
        print("\n".join(f"      {x}" for x in lines))
        worst = max(worst, code)
    for ns in name:
        K.k("delete", "ns", ns, "--wait=false")
    K.try_k("delete", "pod", "load", "--ignore-not-found", "--wait=false")
    return worst


if __name__ == "__main__":
    sys.exit(main())
