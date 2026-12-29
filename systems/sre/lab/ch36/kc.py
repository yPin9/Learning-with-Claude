"""Part 6 共用的小工具：從 Python 呼叫 kubectl，等到某件事成立，在叢集裡量成功率。

只認名稱是 sre- 開頭、由 cluster/up.sh 建的 kind 叢集；每次都明寫 context，不看你目前切到哪一座。
"""
import json
import subprocess
import time
from pathlib import Path


def sh(*cmd, input=None, check=True, timeout=60):
    try:
        r = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        if check:
            raise SystemExit(f"逾時 {timeout} 秒：{' '.join(cmd)[:120]}") from None
        return None
    if check and r.returncode:
        raise SystemExit(f"失敗（{r.returncode}）：{' '.join(cmd)[:160]}\n{r.stderr.strip()}")
    return r


class Kube:
    def __init__(self, name):
        assert name.startswith("sre-"), "只操作 sre- 開頭的練習叢集"
        self.name, self.ctx = name, f"kind-{name}"
        self.control = f"{name}-control-plane"

    def k(self, *args, **kw):
        """kubectl，回傳標準輸出（去掉尾端空白）。"""
        return sh("kubectl", "--context", self.ctx, *args, **kw).stdout.strip()

    def try_k(self, *args, **kw):
        """允許失敗的 kubectl：回傳 (結束碼, 標準輸出＋錯誤)。逾時回 (124, "逾時")。"""
        r = sh("kubectl", "--context", self.ctx, *args, check=False, **kw)
        return (124, "逾時") if r is None else (r.returncode, (r.stdout + r.stderr).strip())

    def apply(self, text):
        return self.k("apply", "-f", "-", input=text)

    def obj(self, *args):
        return json.loads(self.k("get", *args, "-o", "json"))

    def pods(self, app):
        """這個標籤底下的 Pod，不含正在關閉的。"""
        return [p for p in self.obj("pods", "-l", f"app={app}")["items"] if "deletionTimestamp" not in p["metadata"]]

    def names(self, app):
        return sorted(p["metadata"]["name"] for p in self.pods(app))

    def ready(self, app):
        return sorted(p["metadata"]["name"] for p in self.pods(app) if is_ready(p))

    def rollout(self, app, timeout=60):
        self.k("rollout", "status", f"deploy/{app}", f"--timeout={timeout}s", timeout=timeout + 10)

    def restarts(self, app):
        return sum(c["restartCount"] for p in self.pods(app) for c in p["status"].get("containerStatuses", []))

    def fault(self, pod, query):
        """對一個 Pod 注入故障，例如 fault(pod, "error=1&ready=0")。"""
        code = f"from srelab.svc import get; print(*get('http://127.0.0.1:8080/fault?{query}', method='POST'))"
        out = self.k("exec", pod, "--", "python", "-c", code)
        assert out.startswith("200"), out

    def pinger(self, targets, name="pinger", every=0.2, node=None, script=None):
        """在叢集裡開一個一直發請求的 Pod（每次都建新連線）。targets 例如 ["http://order/"]。"""
        code = Path(script or Path(__file__).with_name("pinger.py")).read_text(encoding="utf-8")
        spec = {"restartPolicy": "Never", "terminationGracePeriodSeconds": 0, "containers": [
            {"name": "p", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never",
             "command": ["python", "-c", code, str(every), *targets]}]}
        if node:
            spec["nodeName"] = node
        self.apply(json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name}, "spec": spec}))
        self.k("wait", f"pod/{name}", "--for=condition=Ready", "--timeout=30s")
        until(lambda: self.k("logs", name, "--tail=1"), 10)
        return name

    def now(self):
        """叢集裡的時鐘。你的電腦和虛擬機的時間不一定相同，要切時間段就用這個。"""
        return float(sh("docker", "exec", f"{self.name}-worker", "date", "+%s.%N").stdout)

    def rate(self, name, since, until_, col=0):
        """pinger 在一段時間裡的 (成功, 總數)。沒有任何一筆就報錯，不回 100%。"""
        rows = [ln.split() for ln in self.k("logs", name).splitlines()]
        xs = [r[1 + col] for r in rows if since <= float(r[0]) < until_]
        assert xs, "這段時間沒有任何請求，沒有量到"
        return sum(x == "200" for x in xs), len(xs)


def is_ready(pod):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))


def until(fn, timeout, every=0.2):
    """等到 fn() 為真，回傳花了幾秒；等不到就報錯。"""
    t0 = time.monotonic()
    while not fn():
        if time.monotonic() - t0 > timeout:
            raise SystemExit(f"等了 {timeout} 秒還沒發生")
        time.sleep(every)
    return time.monotonic() - t0


def about(seconds, cuts=(2, 5, 10, 20, 30, 60, 120)):
    """秒數每次不同，只報落在哪一格。"""
    return next((f"{c} 秒內" for c in cuts if seconds <= c), f"超過 {cuts[-1]} 秒")
