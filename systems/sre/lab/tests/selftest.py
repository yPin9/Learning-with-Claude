"""共用模組的自我檢查。每一項都有「弄壞會變紅」的對照。執行：uv run python -m tests.selftest"""
import math
import random
import sys

from srelab import data, kube, load, metrics, slo, traffic
from srelab.onsale import Setup, run
from srelab.resilience import AdaptiveThrottle, Breaker, Bulkhead, RetryBudget, TokenBucket, backoff
from srelab.sim import Caller, Recorder, Request, Server, Sim, closed_loop, exp, fixed, open_loop, pct
from srelab.svc import get, service

FAILED = []


def check(name, ok, detail=""):
    print(("通過  " if ok else "失敗  ") + name + (f"：{detail}" if detail and not ok else ""))
    if not ok:
        FAILED.append(name)


def raises(kind, fn):
    try:
        fn()
    except kind:
        return True
    return False


def t_sim():
    sim = Sim(3)                                                   # M/M/1：平均等待＋服務 = 服務 / (1 − 利用率)
    rec, s = Recorder(sim), Server(sim, "s", 1, exp(0.1))
    open_loop(sim, 7, s.submit, rec, 20000)
    sim.run(20000)
    lat = rec.between(0, 20000)["lat"]
    check("模擬的平均停留時間符合 M/M/1 公式（誤差 5% 內）", abs(sum(lat) / len(lat) - 0.1 / 0.3) < 0.017,
          f"{sum(lat) / len(lat):.3f}")
    check("worker 忙碌比例等於利用率", abs(s.busy_time / 20000 - 0.7) < 0.02)
    sim = Sim(1)
    rec, s = Recorder(sim), Server(sim, "s", 1, fixed(1.0), queue=0)
    closed_loop(sim, 3, 0.1, s.submit, rec, 5)
    sim.run(5)
    check("隊伍上限 0 時會拒絕，worker 一次只有一個", s.rejected > 0 and 4 <= s.done <= 5, f"{s.rejected} {s.done}")
    sim = Sim(1)
    s, got = Server(sim, "s", 1, fixed(5)), []
    Caller(sim, s, timeout=1, retries=2).call(Request(0), lambda ok, why: got.append((sim.now, ok, why)))
    sim.run(30)
    check("逾時後重試 2 次，共 3 次嘗試、第 3 秒放棄", got == [(3.0, False, "timeout")] and s.arrived == 3, str(got))
    check("對方不知道我們放棄了，3 筆都做完、都是白工", (s.done, s.wasted) == (3, 3))
    check("沒有資料的百分位是 nan，不是 0", math.isnan(pct([], 99)) and pct([1, 2, 3, 4], 50) == 2)


def t_resilience():
    b = RetryBudget(0.1, 5)
    n = 0
    for _ in range(1000):
        b.on_request(0)
        n += b.allow_retry(0)
    check("重試預算把全面失敗時的重試壓在約 10%", 100 <= n <= 106, str(n))
    br = Breaker(minimum=10, cooldown=5, probes=2)
    for i in range(10):
        br.record(i * 0.1, False)
    seq = [br.state, br.allow(2.0), br.allow(6.0), br.allow(6.0), br.allow(6.0)]
    br.record(6.1, True), br.record(6.1, True)
    check("斷路器：打開→擋住→半開只放 2 個→關閉", seq == ["open", False, True, True, False] and br.state == "closed", str(seq))
    bh = Bulkhead(2)
    check("隔艙第 3 個被拒，放掉一個後又能進", [bh.acquire(), bh.acquire(), bh.acquire(), bh.release(), bh.acquire()] == [True, True, False, None, True])
    tb = TokenBucket(10, 5)
    check("限流：10 秒最多放 5 + 100 個", 104 <= sum(tb.allow(i / 100) for i in range(1000)) <= 105)
    th = AdaptiveThrottle(2)
    for _ in range(100):
        th.record(0, True)
    p0 = th.probability(0)
    for _ in range(300):
        th.record(0, False)
    check("自我節流：全成功時不拒絕，大量被拒後約一半", p0 == 0 and 0.45 < th.probability(0) < 0.52)
    rng = random.Random(1)
    xs = [backoff(3, 0.1, 10, rng) for _ in range(2000)]
    check("抖動落在 0～0.8 秒，沒有抖動時固定 0.8", 0 <= min(xs) and max(xs) <= 0.8 and backoff(3, 0.1, 10, None) == 0.8)


def t_metrics():
    r = metrics.Registry()
    c, h = r.counter("x_total"), r.histogram("d", buckets=(0.1, 1))
    c.inc(code=200), c.inc(2, code=500, path='a"b')
    for v in (0.05, 0.5, 0.5, 3):
        h.observe(v)
    p = metrics.parse(r.expose())
    check("輸出再解析，數值相同", p["x_total", (("code", "200"),)] == 1 and p["d_bucket", (("le", "+Inf"),)] == 4)
    check("序列數：2 條 counter + 5 條 histogram", r.series() == 7, str(r.series()))
    check("壞掉的行會報錯，不默默略過", raises(ValueError, lambda: metrics.parse("x_total{oops 3")))
    check("histogram 分位：桶內線性內插", abs(metrics.quantile(0.5, [(0.1, 1), (1, 3), (math.inf, 4)]) - 0.55) < 1e-9)
    check("落在最後一桶只回最大有限上界", metrics.quantile(0.99, [(0.1, 1), (1, 3), (math.inf, 4)]) == 1)
    check("counter 往下減會被擋", raises(AssertionError, lambda: c.inc(-1)))


def t_slo():
    check("30 天窗的門檻是 14.4、6、1", [round(slo.factor(s, h, 30), 6) for s, h in ((.02, 1), (.05, 6), (.1, 72))] == [14.4, 6, 1])
    check("沒有事件時 SLI 報錯，不當成 100%", raises(ValueError, lambda: slo.sli(0, 0)))
    n = 28 * 1440
    quiet, bad = [100] * n, [0] * n
    check("一切正常時不響", not any(iv for _, iv in slo.evaluate(slo.Series(quiet, bad), 0.999).values()))
    for m in range(20000, 20030):
        bad[m] = 100
    fast = slo.evaluate(slo.Series(quiet, bad), 0.999)["fast"][1]
    check("全壞 30 分鐘：1 分鐘內響、停止後 5 分鐘內停", len(fast) == 1 and fast[0][0] == 20001 and fast[0][1] <= 20036, str(fast))


def t_case():
    n, b = map(sum, traffic.load("checkout"))
    check("2 月訂單旅程的 SLI 遠低於 99.5%", 0.60 < slo.sli(n, b) < 0.67, f"{slo.sli(n, b):.4f}")
    n, b = map(sum, traffic.load("browse"))
    check("2 月查活動的預算用掉八成以上但沒超過", 0.8 < slo.used(n, b, 0.999) < 1, f"{slo.used(n, b, 0.999):.2f}")
    check("事故、告警、變更都讀得到", (len(data.rows("incidents")), len(data.rows("actions"))) == (26, 39))
    ids = {r["id"] for r in data.rows("incidents")}
    check("行動項、告警、變更引用的事故都存在", all(r["incident"] in ids for t in ("actions", "alerts", "changes")
                                       for r in data.rows(t) if r["incident"]))


def t_onsale():
    late = lambda o: (lambda r: r["good"] / max(1, r["good"] + r["bad"]))(o["rec"].between(360, 480))
    base = late(run(Setup(minutes=8)))
    calm = late(run(Setup(minutes=8, slow=1.0)))
    once = late(run(Setup(minutes=8, edge_retries=0, seat_retries=0)))
    check("觸發因素消失 4 分鐘後仍然全壞；沒有觸發或不重試就正常", base < 0.02 and calm > 0.99 and once > 0.99,
          f"{base:.2f} {calm:.2f} {once:.2f}")
    check("同一個種子兩次結果相同", late(run(Setup(minutes=8, budget=True))) == late(run(Setup(minutes=8, budget=True))))


def t_kube():
    c = kube.Cluster({"n1": 2000, "n2": 2000})
    c.apply("web", 4)
    c.tick(4)
    check("4 個 Pod 都就緒", c.ready("web") == 4)
    c.nodes["n1"]["up"] = False
    c.tick(5)
    check("節點失聯後在另一台補回", c.ready("web") == 4 and all(p.node == "n2" for p in c.of("web")))
    c.apply("web", 4, version="v2", broken=("v2",))
    c.tick(10)
    check("壞版本推不下去，舊版 4 個還在服務", c.ready("web") == 4 and c.state("web")["pending"] == 1, str(c.state("web")))
    c.apply("web", 6)
    c.tick(10)
    check("放不下就停在 Pending，不會消失", c.state("web")["pending"] == 2, str(c.state("web")))


def t_svc():
    logs = []
    with service("seat", workers=2, work_ms=10) as down, service("order", workers=4, work_ms=5, down=[down.url], log=logs.append) as up:
        trace = "ab" * 16
        code, _ = get(up.url, headers={"traceparent": f"00-{trace}-{'cd' * 8}-01"})
        check("兩層服務正常回 200，日誌帶同一個 trace id", code == 200 and trace in logs[0])
        get(down.url + "/fault?error=1", method="POST")
        check("下游全錯時上游回 502", get(up.url)[0] == 502)
        get(down.url + "/fault?error=0&ready=0", method="POST")
        check("readyz 變 503 時 healthz 仍是 200", (get(down.url + "/readyz")[0], get(down.url + "/healthz")[0]) == (503, 200))
        check("不認得的故障欄位回 400", get(down.url + "/fault?oops=1", method="POST")[0] == 400)
        m = metrics.parse(get(up.url + "/metrics")[1])
        check("指標記到 1 次 200、1 次 502", m["http_requests_total", (("code", "200"),)] == 1 == m["http_requests_total", (("code", "502"),)])
    with service("one", workers=2, work_ms=20, queue=4) as s:                  # 上限每秒 100 筆
        r = load.run(s.url, "open", rate=200, seconds=1.0, conns=16).summary()
        check("送來兩倍於容量時，一部分被拒", 0 < r["ok"] < r["sent"] == 200, str(r))
    with service("two", workers=2, work_ms=20) as s:
        r = load.run(s.url, "open", rate=40, seconds=1.0, conns=8).summary()
        check("容量內全部成功", r["ok"] == r["sent"] == 40, str(r))
    check("壓測器拒絕打外部主機", raises(SystemExit, lambda: load.run("http://example.com/")))


if __name__ == "__main__":
    for f in (t_sim, t_resilience, t_metrics, t_slo, t_case, t_onsale, t_kube, t_svc):
        f()
    print(f"\n失敗 {len(FAILED)} 項" if FAILED else "\n全部通過")
    sys.exit(bool(FAILED))
