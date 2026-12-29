"""用拋棄式容器跑真的 PostgreSQL（可以加一個串流複寫的副本）。Ch 31、33、35 共用。
沒有 Docker 就以 77 結束，代表沒有測。不開對外 port，不掛本機資料夾，結束時只刪自己建的東西。"""
import os
import random
import subprocess
import sys
import threading
import time

IMAGE = os.environ.get("PG_IMAGE", "postgres:18.7-alpine")
DATA = "/var/lib/postgresql/18/docker"
DONE = "\x01done"


class SqlError(RuntimeError):
    pass


def docker(*a, ok=False, **kw):
    r = subprocess.run(["docker", *a], capture_output=True, text=True, **kw)
    if r.returncode and not ok:
        raise RuntimeError(f"docker {a[0]} 失敗：{r.stderr.strip()[-400:]}")
    return r.stdout.strip()


def need_docker():
    try:
        good = subprocess.run(["docker", "info"], capture_output=True).returncode == 0
    except FileNotFoundError:
        good = False
    if not good:
        print("沒有測：這一段需要 Docker，指令不在或連不上服務", file=sys.stderr)
        sys.exit(77)


class Session:
    """一條一直開著的連線。sql() 回傳文字；出錯丟 SqlError。"""

    def __init__(self, box):
        self.p = subprocess.Popen(["docker", "exec", "-i", box, "psql", "-X", "-q", "-A", "-t", "-U", "postgres", "-h", "127.0.0.1"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)

    def sql(self, q):
        self.p.stdin.write(f"{q}\n;\n\\echo {DONE}\n")
        self.p.stdin.flush()
        out = []
        for line in self.p.stdout:
            line = line.rstrip("\n")
            if line == DONE:
                break
            out.append(line)
        else:
            raise SqlError("連線斷了：" + " ".join(out)[-200:])
        bad = [x for x in out if x.startswith(("ERROR", "FATAL"))]
        if bad:
            raise SqlError(bad[0])
        return "\n".join(x for x in out if x)

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)


class Lab:
    """with Lab("ch31") as lab: a = lab.primary(...); b = lab.replica(a, ...)"""

    def __init__(self, tag):
        need_docker()
        self.tag, self.boxes, self.net = f"sre-{tag}-{os.getpid()}", [], None

    def __enter__(self):
        docker("network", "create", "--internal", self.tag)
        self.net = self.tag
        return self

    def __exit__(self, *_):
        for b in reversed(self.boxes):
            docker("rm", "-fv", b, ok=True)
        if self.net:
            docker("network", "rm", self.net, ok=True)

    def _run(self, name, *a):
        box = f"{self.tag}-{name}"
        self.boxes.append(box)
        docker("run", "-d", "--name", box, "--hostname", name, "--network", self.net, "--memory", "700m", *a)
        return box

    def primary(self, *conf, name="a", cpus="2"):
        args = [x for c in ("fsync=off", "max_connections=60", *conf) for x in ("-c", c)]
        box = self._run(name, "--cpus", cpus, "-e", "POSTGRES_PASSWORD=lab", IMAGE, *args)
        ready(box)
        docker("exec", box, "sh", "-c", f"echo 'host replication all all trust' >> {DATA}/pg_hba.conf; echo 'host all all all trust' >> {DATA}/pg_hba.conf")
        docker("exec", box, "psql", "-U", "postgres", "-c", "select pg_reload_conf()")
        return box

    def replica(self, src, *conf, name="b", cpus="2"):
        args = " ".join(f"-c {c}" for c in ("fsync=off", *conf))
        host = src.rsplit("-", 1)[1]
        box = self._run(name, "--cpus", cpus, "--user", "postgres", "--entrypoint", "sh", IMAGE, "-c",
                        f"pg_basebackup -h {host} -U postgres -D {DATA} -R -X stream -c fast && chmod 700 {DATA} && exec postgres -c listen_addresses='*' {args}")
        ready(box)
        return box


def ready(box, limit=60):
    end = time.monotonic() + limit
    while time.monotonic() < end:
        # 映像檔初始化時的暫時伺服器只聽 unix socket，用 127.0.0.1 才等得到正式的那一個
        if subprocess.run(["docker", "exec", box, "pg_isready", "-q", "-h", "127.0.0.1", "-U", "postgres"], capture_output=True).returncode == 0:
            return
        time.sleep(0.2)
    raise RuntimeError(f"{box} 沒有就緒：" + docker("logs", "--tail", "5", box, ok=True))


class Load:
    """開放式的前台流量：每秒 rate 筆，延遲從「該送出的時刻」算起。make(rng) 回傳一句 SQL。"""

    def __init__(self, box, make, rate=50, conns=8, seed=1):
        self.done, self.errors, self.stop_at, self.lock = [], [], float("inf"), threading.Lock()
        self.make, self.rate, self.rng, self.n = make, rate, random.Random(seed), 0
        self.sessions = [Session(box) for _ in range(conns)]
        for s in self.sessions:
            s.sql("select 1")
        self.t0 = time.monotonic()
        self.threads = [threading.Thread(target=self._work, args=(s,), daemon=True) for s in self.sessions]
        for t in self.threads:
            t.start()

    def _work(self, s):
        while True:
            with self.lock:
                due = self.t0 + self.n / self.rate
                self.n += 1
                q = self.make(self.rng)
            if due > self.stop_at:
                return
            time.sleep(max(0, due - time.monotonic()))
            try:
                s.sql(q)
                self.done.append((due, time.monotonic() - due))
            except SqlError as e:
                self.errors.append(str(e))

    def recent(self, seconds=1.0):
        """最近幾秒最慢的一筆。沒有資料回傳 None，不要當成 0。"""
        now = time.monotonic()
        xs = [d for at, d in self.done[-500:] if at + d >= now - seconds]
        return max(xs) if xs else None

    def end(self):
        """不再產生新的；已經該送出、還在排隊的，仍然要送完並計入。"""
        self.stop_at = time.monotonic()
        for t in self.threads:
            t.join(60)
        for s in self.sessions:
            s.close()
        return self.done


def shape(done, limit):
    if not done:
        return "沒有量到任何一筆"
    ds = [d for _, d in done]
    return f"{len(ds):4d} 筆，最久等 {max(ds):5.2f} 秒，超過 {limit:g} 秒的 {sum(d > limit for d in ds):3d} 筆"
