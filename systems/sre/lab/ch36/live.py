"""真的叢集：調和迴圈會改回什麼、不會改回什麼，以及控制平面不見時還剩什麼。

先 bash cluster/up.sh sre-ch36，再 uv run python -m ch36.live
"""
import re
import sys
import time

from ch02.text import pad

from .kc import Kube, about, sh, until

ORDER = open("cluster/order.yaml", encoding="utf-8").read()
K = Kube(sys.argv[1] if len(sys.argv) > 1 else "sre-ch36")
MANIFEST = "/etc/kubernetes/manifests/kube-apiserver.yaml"


def want():
    return int(K.k("get", "deploy/order", "-o", "jsonpath={.spec.replicas}"))


def settle(n, timeout=40):
    return until(lambda: len(K.names("order")) == n == len(K.ready("order")), timeout)


def relay():
    print("[接力] 套用一份部署檔，誰做了什麼（取自叢集事件）")
    K.apply(ORDER)
    K.rollout("order")
    seen = []
    until(lambda: "Started" in K.k("get", "events"), 15)
    text = {"ScalingReplicaSet": "建立 ReplicaSet，要 2 份", "SuccessfulCreate": "建立 Pod（只是一筆紀錄，還沒有地方跑）",
            "Scheduled": "替 Pod 挑一個節點，寫回紀錄", "Started": "在自己的節點上把容器跑起來"}
    for reason in text:
        for e in K.obj("events")["items"]:
            who = e.get("reportingComponent") or e["source"]["component"]
            if e["reason"] == reason and (who, reason) not in seen:
                seen.append((who, reason))
                print(f"  {pad(who, 24)}{pad(e['involvedObject']['kind'], 12)}{text[reason]}")
    print(f"  Pod 放在 {len({p['spec']['nodeName'] for p in K.pods('order')})} 個不同的節點")


def kill_one():
    old = K.names("order")
    K.k("delete", "pod", old[0], "--wait=false")
    sec = until(lambda: len(K.ready("order")) == 2 and old[0] not in K.names("order"), 30)
    print(f"[刪掉一個 Pod] {about(sec)}補好；{len(set(K.names('order')) - set(old))} 個是新名字，不是原來那個復活")


def leave():
    print("[改一個標籤] 把其中一個 Pod 的 app=order 改成 app=order-debug")
    pod = K.names("order")[0]
    K.k("label", "pod", pod, "app=order-debug", "--overwrite")
    settle(2)
    eps = K.obj("endpointslices", "-l", "kubernetes.io/service-name=order")["items"][0]["endpoints"]
    print(f"  叢集補了一個，標籤是 order 的有 {len(K.names('order'))} 個；被改的那個還在跑："
          f"{'是' if K.names('order-debug') == [pod] else '否'}；Service 還會送流量給它：{'是' if pod in str(eps) else '否'}")
    K.k("label", "pod", pod, "app=order", "--overwrite")
    settle(2)
    print(f"  標籤改回來 → 一下子有 3 個，多的被砍掉，剩 {len(K.names('order'))} 個")


def by_hand():
    print("[有人用手改了叢集] 檔案一直沒有動，寫的是 2 份")
    rs = K.k("get", "rs", "-l", "app=order", "-o", "name").splitlines()[0]
    K.k("scale", rs, "--replicas=5")
    time.sleep(4)
    n = len(K.names("order"))
    print(f"  {pad('把 ReplicaSet 改成 5 份', 30)}4 秒後 {n} 份　被上一層的 Deployment 改回來")
    K.k("scale", "deploy/order", "--replicas=5")
    settle(5)
    time.sleep(4)
    print(f"  {pad('把 Deployment 改成 5 份', 30)}4 秒後 {len(K.names('order'))} 份　上面沒有別人，你改的就是新的期望")
    out = K.apply(ORDER)
    settle(2)
    print(f"  {pad('重新套用檔案', 30)}剩下 {len(K.names('order'))} 份　（{verdict(out)}）")
    K.k("set", "env", "deploy/order", "DEBUG=1")
    K.rollout("order")
    out = K.apply(ORDER)
    env = K.obj("deploy/order")["spec"]["template"]["spec"]["containers"][0].get("env")
    print(f"  {pad('加一個檔案裡沒有的環境變數', 30)}重新套用說「{verdict(out)}」，變數還在：{'是' if env else '否'}")


def verdict(out):
    return re.search(r"deployment\.apps/order (\w+)", out)[1]


def drop_field():
    print("[把 replicas 從檔案拿掉] 目前 5 份，新的檔案不寫份數")
    new = re.sub(r"^  replicas: 2\n", "", ORDER, flags=re.M)
    for text, first in (("直接套用新檔案", False), ("先改「上次套用的紀錄」，再套用", True)):
        K.apply(ORDER)
        K.k("scale", "deploy/order", "--replicas=5")
        settle(5)
        if first:
            K.k("apply", "set-last-applied", "-f", "-", input=new)
        K.apply(new)
        print(f"  {pad(text, 34)}期望變成 {want()} 份")
        settle(want())
    K.apply(ORDER)
    settle(2)


def api_up():
    return K.try_k("--request-timeout=3s", "get", "--raw", "/readyz", timeout=10)[0] == 0


def node_curl(pod_ip, query):
    """API 伺服器不在時不能用 kubectl exec，從節點直接打 Pod。"""
    sh("docker", "exec", f"{K.name}-worker", "curl", "-fsS", "-m", "5", "-X", "POST", f"http://{pod_ip}:8080/fault?{query}")


def pct(name, a, b, col=0):
    ok, n = K.rate(name, a, b, col)
    return f"{ok / n:>4.0%}"


def crash(pod):
    """在節點上直接砍掉這個 Pod 的容器，等節點把它重新跑起來。"""
    on = ("docker", "exec", pod["spec"]["nodeName"], "crictl")
    find = (*on, "ps", "-q", "--name", "order", "--label", f"io.kubernetes.pod.name={pod['metadata']['name']}")
    was = sh(*find).stdout.strip()
    sh(*on, "stop", "-t", "0", was)
    return until(lambda: sh(*find).stdout.strip() not in ("", was), 30)


def bad_pod(pod, label):
    """一個 Pod 開始全部回錯，並且自己說「不要送給我」。等 5 秒讓叢集反應，再量 4 秒。"""
    ip = pod["status"]["podIP"]
    node_curl(ip, "error=1&ready=0")
    time.sleep(5)
    a = K.now()
    time.sleep(4)
    b = K.now()
    node_curl(ip, "error=0&ready=1")
    time.sleep(3)
    marks.append((label, a, b))


def headless():
    """關掉 API 伺服器，再把整個控制平面節點凍結。結束時一定復原。"""
    bad = K.pods("order")[0]
    ip = K.k("get", "svc/order", "-o", "jsonpath={.spec.clusterIP}")
    ping = K.pinger(["http://order/", f"http://{ip}/"], node=f"{K.name}-worker2")
    time.sleep(2)
    bad_pod(bad, "平常，一個 Pod 開始回錯")
    sh("docker", "exec", K.control, "mv", MANIFEST, "/root/")
    try:
        until(lambda: not api_up(), 40)
        a = K.now()
        time.sleep(4)
        marks.append(("API 伺服器關掉", a, K.now()))
        bad_pod(bad, "API 伺服器關掉，一個 Pod 開始回錯")
        sec = crash(bad)
        code, _ = K.try_k("--request-timeout=3s", "delete", "pod", bad["metadata"]["name"], timeout=10)
        print("[API 伺服器不在的時候]")
        print(f"  容器當掉：{about(sec)}由節點自己重啟；kubectl 刪 Pod：{'做得到' if code == 0 else '做不到'}")
    finally:
        sh("docker", "exec", K.control, "mv", f"/root/{MANIFEST.rsplit('/', 1)[1]}", MANIFEST)
    until(api_up, 60)
    until(lambda: len(K.ready("order")) == 2, 40)
    time.sleep(2)
    sh("docker", "pause", K.control)
    try:
        time.sleep(3)
        a = K.now()
        time.sleep(5)
        marks.append(("整個控制平面節點凍結", a, K.now()))
        time.sleep(3)                                  # 最後送出的那幾筆也要在凍結期間等到結果
    finally:
        sh("docker", "unpause", K.control)
    until(api_up, 60)
    time.sleep(2)
    print("[使用者看到的成功率]                      用服務名稱　　用位址")
    for label, a, b in marks:
        print(f"  {pad(label, 42)}{pct(ping, a, b, 0)}　　　　{pct(ping, a, b, 1)}")
    where = {p["spec"]["nodeName"] for p in K.obj("pods", "-n", "kube-system", "-l", "k8s-app=kube-dns")["items"]}
    print(f"  名稱查詢服務（CoreDNS）放在：{'、'.join(sorted(w.removeprefix(K.name + '-') for w in where))}")


marks = []
if __name__ == "__main__":
    relay(), kill_one(), leave(), by_hand(), drop_field(), headless()
