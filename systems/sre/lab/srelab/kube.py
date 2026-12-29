"""迷你叢集：用幾個調和迴圈（reconcile loop）示範 Kubernetes 的核心想法。這是模型，不是 Kubernetes。

每個控制器只做一件事：比較期望與現況，往期望走一步。沒有人記得「上次做到哪裡」。
"""
import itertools


class Pod:
    _n = itertools.count(1)

    def __init__(self, app, version, cpu, boot):
        self.name = f"{app}-{next(Pod._n)}"
        self.app, self.version, self.cpu, self.boot = app, version, cpu, boot
        self.node, self.age, self.ok = None, 0, True

    @property
    def ready(self):
        return self.node is not None and self.ok and self.age >= self.boot


class Cluster:
    def __init__(self, nodes):
        self.nodes = {n: {"cpu": c, "up": True, "cordon": False} for n, c in nodes.items()}
        self.want, self.pods, self.events, self.tick_no = {}, [], [], 0

    def apply(self, app, replicas, cpu=500, version="v1", boot=2, surge=1, unavailable=0, broken=()):
        """宣告期望狀態。broken 裡的版本永遠不會就緒。"""
        assert surge + unavailable > 0, "surge 與 unavailable 都是 0 就永遠換不動"
        self.want[app] = dict(replicas=replicas, cpu=cpu, version=version, boot=boot, surge=surge,
                              unavailable=unavailable, broken=set(broken))

    def of(self, app):
        return [p for p in self.pods if p.app == app]

    def ready(self, app):
        return sum(p.ready for p in self.of(app))

    def free(self, node):
        return self.nodes[node]["cpu"] - sum(p.cpu for p in self.pods if p.node == node)

    def log(self, msg):
        self.events.append((self.tick_no, msg))

    def _remove(self, pod, why):
        self.pods.remove(pod)
        self.log(f"刪除 {pod.name}（{why}）")

    def deployment(self):
        """讓每個 app 的 Pod 數量與版本走向期望，一次最多多開 surge 個、最多少 unavailable 個。"""
        for app, w in self.want.items():
            new = [p for p in self.of(app) if p.version == w["version"]]
            old = [p for p in self.of(app) if p.version != w["version"]]
            room = w["replicas"] + (w["surge"] if old else 0) - len(new) - len(old)
            for _ in range(max(0, min(room, w["replicas"] - len(new)))):
                p = Pod(app, w["version"], w["cpu"], w["boot"])
                p.ok = w["version"] not in w["broken"]
                self.pods.append(p)
                self.log(f"建立 {p.name} {p.version}")
            spare = self.ready(app) - (w["replicas"] - w["unavailable"])
            for p in sorted(old, key=lambda p: p.ready):
                if not p.ready:
                    self._remove(p, "舊版、未就緒")
                elif spare > 0:
                    self._remove(p, "換成新版")
                    spare -= 1
            for p in new[w["replicas"]:]:
                self._remove(p, "超過期望數量")

    def scheduler(self):
        """只看 requests 放不放得下，不看實際用量。放不下就留在 Pending。"""
        for p in self.pods:
            if p.node is None:
                fit = [n for n, s in self.nodes.items() if s["up"] and not s["cordon"] and self.free(n) >= p.cpu]
                if fit:
                    p.node = max(fit, key=self.free)
                    self.log(f"{p.name} → {p.node}")

    def node_controller(self):
        for p in list(self.pods):
            if p.node and not self.nodes[p.node]["up"]:
                self._remove(p, f"{p.node} 失聯")

    def tick(self, n=1):
        for _ in range(n):
            self.tick_no += 1
            for p in self.pods:
                p.age += p.node is not None
            self.node_controller()
            self.deployment()
            self.scheduler()

    def state(self, app):
        ps = self.of(app)
        return {"want": self.want[app]["replicas"], "pods": len(ps), "ready": self.ready(app),
                "pending": sum(p.node is None for p in ps),
                "versions": {v: sum(p.version == v for p in ps) for v in sorted({p.version for p in ps})}}
