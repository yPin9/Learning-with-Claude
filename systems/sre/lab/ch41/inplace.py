"""原地升級 1.36.4 → 1.37.0：先控制平面、再一個工作節點，旁邊同時量「API 伺服器」和「使用者」。先建好 sre-ch41（1.36）。

kind 官方不支援原地升級，這裡是把新版的 kubeadm、kubelet 和映像檔從 1.37 的節點映像取出來放進去，只為了看過程。
正式環境照你的安裝工具或雲端業者的步驟做，不要照抄這支。
"""
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch36.kc import Kube, sh, until
from ch41.move import HERE, IMAGES

K = Kube("sre-ch41")
NODES = [K.control, f"{K.name}-worker", f"{K.name}-worker2"]
SOURCE = "sre-ch41-source"                             # 暫時的容器，只用來取出新版的檔案
NEEDED = r"registry\.k8s\.io/(kube-(apiserver|controller-manager|scheduler|proxy)|etcd|coredns/coredns|pause):"
SKIP_CHECK = "--ignore-preflight-errors=SystemVerification"   # kind 的節點沒有核心設定檔，kind 自己安裝時也略過這一項


def inside(node, *cmd, check=True, timeout=400):
    r = sh("docker", "exec", node, *cmd, check=check, timeout=timeout)
    return re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)


def carry():
    """把 1.37 的程式和映像檔送進每個節點。真實世界是裝套件，節點自己去下載映像檔。"""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            sh("docker", "run", "-d", "--privileged", "--name", SOURCE, "--entrypoint", "containerd", IMAGES["1.37"])
            until(lambda: sh("docker", "exec", SOURCE, "ctr", "version", check=False).returncode == 0, 30)
            for f in ("kubeadm", "kubelet"):
                sh("docker", "cp", f"{SOURCE}:/usr/bin/{f}", f"{tmp}/{f}")
            refs = [x for x in inside(SOURCE, "ctr", "-n", "k8s.io", "images", "ls", "-q").split() if re.match(NEEDED, x)]
            assert len(refs) >= 6, f"映像檔不齊：{refs}"
            small = [x for x in refs if re.search(r"/(kube-proxy|coredns|pause):", x)]   # 工作節點用不到控制平面的映像檔
            for name, some in (("all", refs), ("small", small)):
                with open(f"{tmp}/{name}.tar", "wb") as out:
                    subprocess.run(["docker", "exec", SOURCE, "ctr", "-n", "k8s.io", "images", "export", "-", *some], stdout=out, check=True)
        finally:
            sh("docker", "rm", "-fv", SOURCE, check=False)

        def send(node):
            sh("docker", "cp", f"{tmp}/kubeadm", f"{node}:/usr/bin/kubeadm")
            sh("docker", "cp", f"{tmp}/kubelet", f"{node}:/usr/bin/kubelet.new")
            for _ in range(3):                         # 匯入重做也沒關係；偶爾會失敗一次，原因還沒找到
                with open(f"{tmp}/{'all' if node == K.control else 'small'}.tar", "rb") as src:
                    r = subprocess.run(["docker", "exec", "-i", node, "ctr", "-n", "k8s.io", "images", "import", "-"], stdin=src, capture_output=True, text=True)
                if r.returncode == 0:
                    return
                time.sleep(2)
            raise SystemExit(f"{node} 匯入映像檔三次都失敗：{r.stderr[-400:]}")
        with ThreadPoolExecutor(3) as ex:
            list(ex.map(send, NODES))


class ApiWatch:
    """從你的電腦一直問 API 伺服器「好了嗎」，每次最多等一秒。"""

    def __init__(self):
        self.rows, self.on = [], True
        self.t = threading.Thread(target=self.loop, daemon=True)
        self.t.start()

    def loop(self):
        while self.on:
            t = time.monotonic()
            r = sh("kubectl", "--context", K.ctx, "get", "--raw", "/readyz", "--request-timeout=1s", check=False, timeout=10)
            self.rows.append((t, r is not None and r.returncode == 0))
            time.sleep(0.25)

    def since(self, a):
        """a 之後有多少次問不到，最久連續幾秒。"""
        xs = [(t, ok) for t, ok in self.rows if t >= a]
        assert xs, "這段時間沒有問過，沒有量到"
        worst, start = 0.0, None
        for t, ok in xs:
            start = None if ok else (t if start is None else start)
            worst = max(worst, 0 if start is None else t - start)
        return sum(not ok for _, ok in xs), len(xs), worst


def versions():
    server = re.search(r"Server Version: v(\S+)", K.k("version"))[1]
    kubelets = [n["status"]["nodeInfo"]["kubeletVersion"][1:] for n in K.obj("nodes")["items"]]
    return f"API 伺服器 {server}，節點 {'、'.join(kubelets)}"


def swap_kubelet(node):
    inside(node, "bash", "-c", "mv /usr/bin/kubelet.new /usr/bin/kubelet && systemctl daemon-reload && systemctl restart kubelet")

    def back():
        """剛重啟的 API 伺服器可能連不上，也可能短暫回「沒有權限」，兩種都再等。"""
        code, out = K.try_k("get", "node", node, "-o", 'jsonpath={.status.nodeInfo.kubeletVersion} {.status.conditions[?(@.type=="Ready")].status}')
        return code == 0 and out == "v1.37.0 True"
    until(back, 120, 0.3)


def main():
    K.k("apply", "-f", str(HERE / "app/kaiyan.yaml"))
    carry()
    for n in ("order", "seat"):
        K.rollout(n)
    print(f"[開始之前] {versions()}")
    ping = K.pinger(["http://order/"], every=0.2, node=K.control)
    watch = ApiWatch()
    time.sleep(2)

    def step(text, work):
        a, t = K.now(), time.monotonic()
        work()
        time.sleep(1)
        b, (bad, n, worst) = K.now(), watch.since(t)
        time.sleep(2)
        until(lambda: K.try_k("get", "pod", ping)[0] == 0, 60, 0.5)
        ok, tot = K.rate(ping, a, b)
        print(f"[{text}] 約 {round((time.monotonic() - t) / 10) * 10} 秒\n  API 伺服器：{bad}/{n} 次問不到，最久連續 {worst:.0f} 秒\n  使用者：{tot - ok}/{tot} 筆失敗")

    step("升級控制平面", lambda: inside(K.control, "kubeadm", "upgrade", "apply", "v1.37.0", "-y", SKIP_CHECK))
    print(f"  現在：{versions()}")

    def worker():
        node = NODES[1]
        code, out = K.try_k("drain", node, "--ignore-daemonsets", "--timeout=90s", timeout=100)
        assert code == 0, out
        inside(node, "kubeadm", "upgrade", "node", SKIP_CHECK)
        swap_kubelet(node)
        K.k("uncordon", node)
        for n in ("order", "seat"):
            K.rollout(n)
    step("升級一個工作節點", worker)
    print(f"  現在：{versions()}")
    watch.on = False
    print("[想退回 1.36]")
    out = inside(K.control, "kubeadm", "upgrade", "apply", "v1.36.4", "-y", SKIP_CHECK, check=False)
    print("  " + next((ln.strip(" \t-") for ln in out.splitlines() if "can only be used" in ln), "沒有看到預期的訊息：" + out[-200:]))
    print("[對 1.37 套用老範例抄來的檔案]")
    code, out = K.try_k("apply", "--dry-run=server", "-f", str(HERE / "app/old.yaml"))
    print(f"  {'全部收下' if code == 0 else '被拒絕'}")
    for ln in out.splitlines():
        if "no matches" in ln:
            print("  " + ln[ln.index("no matches"):])


if __name__ == "__main__":
    sys.exit(main())
