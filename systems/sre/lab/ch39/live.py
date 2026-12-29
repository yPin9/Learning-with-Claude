"""真的叢集：滾動更新保護什麼、不保護什麼，退回去退了什麼。先 bash cluster/up.sh sre-ch39。"""
import json
import sys
import time
from pathlib import Path

from ch02.text import pad
from ch36.kc import Kube, about, is_ready, until

K = Kube(sys.argv[1] if len(sys.argv) > 1 else "sre-ch39")
CODE = Path(__file__).with_name("versions.py").read_text(encoding="utf-8")


def app(name, replicas=4, args=(), env=None, config=None, surge="25%", unavail="25%", deadline=600, settle=0):
    """Deployment＋Service。env 是這一版的環境變數；config 是要讀的 ConfigMap 名稱。"""
    c = {"name": "c", "image": "kaiyan/svc:v1", "imagePullPolicy": "Never",
         "command": ["python", "-c", CODE, "--host", "0.0.0.0", "--port", "8080", "--name", name, "--workers", "16", "--drain", "3", *map(str, args)],
         "readinessProbe": {"httpGet": {"path": "/readyz", "port": 8080}, "periodSeconds": 1, "failureThreshold": 2}}
    if env:
        c["env"] = [{"name": k, "value": str(v)} for k, v in env.items()]
    if config:
        c["envFrom"] = [{"configMapRef": {"name": config}}]
    lab = {"app": name}
    return [{"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": name}, "spec": {
                "replicas": replicas, "progressDeadlineSeconds": deadline, "minReadySeconds": settle,
                "strategy": {"rollingUpdate": {"maxSurge": surge, "maxUnavailable": unavail}},
                "selector": {"matchLabels": lab}, "template": {"metadata": {"labels": lab}, "spec": {"containers": [c]}}}},
            {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name},
             "spec": {"selector": lab, "ports": [{"port": 80, "targetPort": 8080}]}}]


def config(name, **data):
    return [{"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": name}, "data": {k: str(v) for k, v in data.items()}}]


def create(*groups):
    return K.apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": [x for g in groups for x in g]}))


def remove(*names, pods=()):
    for kind in ("deploy", "svc"):
        K.k("delete", kind, *names, "--wait=false")
    if pods:
        K.k("delete", "pod", *pods, "--wait=false")


PLANS = (("one", dict(surge=1, unavail=0)), ("def", dict()), ("none", dict(surge=0, unavail=1)), ("all", dict(surge="100%", unavail=0)))


def capacity():
    """四種設定同時更新，每 0.3 秒看一次有幾個就緒、總共幾個。"""
    text = {"one": "多開 1、不准少", "def": "預設（各 25%）", "none": "不多開、可以少 1", "all": "多開一倍、不准少"}
    names = [n for n, _ in PLANS]
    create(*(app(n, args=["--boot", 4], **kw) for n, kw in PLANS))
    for n in names:
        K.rollout(n)
    create(*(app(n, args=["--boot", 4], env={"V": 2}, **kw) for n, kw in PLANS))
    t0, low, high, done = time.monotonic(), dict.fromkeys(names, 99), dict.fromkeys(names, 0), {}
    while len(done) < 4:
        pods = [p for p in K.obj("pods")["items"] if "deletionTimestamp" not in p["metadata"]]
        deploys = {d["metadata"]["name"]: d for d in K.obj("deploy")["items"]}
        for n in names:
            mine = [p for p in pods if p["metadata"]["labels"].get("app") == n]
            low[n], high[n] = min(low[n], sum(map(is_ready, mine))), max(high[n], len(mine))
            if n not in done and finished(deploys[n]):
                done[n] = time.monotonic() - t0
        assert time.monotonic() - t0 < 90, "更新沒有在 90 秒內完成"
        time.sleep(0.3)
    print("[更新的時候少多少] 平常 4 份，新的要 4 秒才就緒")
    for n in names:
        print(f"  {pad(text[n], 20)}就緒最少 {low[n]} 份　同時最多 {high[n]} 份　{about(done[n], (5, 10, 15, 20, 25, 30, 40, 60))}換完")
    remove(*names)


def finished(d):
    s, want = d["status"], d["spec"]["replicas"]
    return (s.get("observedGeneration", 0) >= d["metadata"]["generation"] and s.get("updatedReplicas", 0) == want
            and s.get("availableReplicas", 0) == want and s.get("replicas", 0) == want)


BAD = (("hang", "一直起不來", dict(args=["--boot", 600], deadline=10)),
       ("lie", "每一筆都失敗，卻說自己就緒", dict(args=["--down", "http://nosuch/"], deadline=10)),
       ("six", "每 100 筆錯 6 筆", dict(env={"ERROR": 0.06}, deadline=10)))


def three_bad():
    names = [n for n, *_ in BAD]
    create(*(app(n) for n in names))
    for n in names:
        K.rollout(n)
    ping = K.pinger([f"http://{n}/" for n in names], every=0.04)
    create(*(app(n, **kw) for n, _, kw in BAD))
    says = {n: K.try_k("rollout", "status", f"deploy/{n}", "--timeout=40s") for n in names}
    time.sleep(5)
    a = K.now()
    time.sleep(15)
    b = K.now()
    time.sleep(2)
    print("[三個壞版本] 都從 4 份正常的版本開始更新")
    for i, (n, text, _) in enumerate(BAD):
        ok, tot = K.rate(ping, a, b, i)
        st = K.obj("deploy", n)["status"]
        said = "卡住，結束碼 1" if says[n][0] else "successfully rolled out"
        print(f"  {pad(text, 28)}新版 {st.get('updatedReplicas', 0)} 個　就緒共 {st.get('readyReplicas', 0)} 個　使用者成功 {ok / tot:>4.0%}　{said}")
    print(f"  第一個的訊息：{says['hang'][1].splitlines()[-1]}")
    time.sleep(3)
    spec = K.obj("deploy", "hang")["spec"]["template"]["spec"]["containers"][0]["command"]
    print(f"  過了期限又等了二十秒以上，叢集有沒有自己退回去：{'沒有' if '600' in spec else '有'}")
    t = K.now()
    K.k("rollout", "undo", "deploy/six")
    K.rollout("six")
    print(f"  對第三個下 rollout undo：{about(K.now() - t)}換回來")
    remove(*names, pods=[ping])


EARLY = (("quick", "就緒就算數（預設）", 0), ("calm", "就緒後還要撐 10 秒", 10))


def early_start():
    """啟動時一切正常，6 秒後才當掉。先放著跑，等三個壞版本做完再看。"""
    names = [n for n, *_ in EARLY]
    create(*(app(n, settle=s, unavail=0, surge=1) for n, _, s in EARLY))
    for n in names:
        K.rollout(n)
    ping = K.pinger([f"http://{n}/" for n in names], name="death", every=0.04)
    a = K.now()
    create(*(app(n, settle=s, unavail=0, surge=1, env={"DIE_AFTER": 6}) for n, _, s in EARLY))
    return ping, a


def early_end(ping, a):
    until(lambda: K.now() > a + 37, 60)
    print("[就緒 6 秒後才當掉的版本] 更新開始後的 35 秒")
    for i, (n, text, _) in enumerate(EARLY):
        ok, tot = K.rate(ping, a, a + 35, i)
        old = sum("env" not in p["spec"]["containers"][0] for p in K.pods(n))
        print(f"  {pad(text, 24)}舊版還剩 {old} 份　失敗 {tot - ok} / {tot} 筆")
    remove(*(e[0] for e in EARLY), pods=[ping])


def undo_config():
    """新版連同設定一起改；退回去時設定有沒有跟著退。"""
    cases = (("same", "設定原地改（同一個名稱）", "same-cfg", "same-cfg"), ("named", "設定換名稱（一版一份）", "named-cfg-1", "named-cfg-2"))
    create(*(config(old, ERROR=0) for *_, old, _ in cases), *(app(n, env={"V": 1}, config=old) for n, _, old, _ in cases))
    for n, *_ in cases:
        K.rollout(n)
    ping = K.pinger([f"http://{n}/" for n, *_ in cases], name="cfg", every=0.05)
    create(*(config(new, ERROR=1) for *_, new in cases), *(app(n, env={"V": 2}, config=new) for n, _, _, new in cases))
    for n, *_ in cases:
        K.rollout(n)
    def look(sec=4):
        time.sleep(4)
        a = K.now()
        time.sleep(sec)
        b = K.now()
        time.sleep(1)
        return [ok / tot for ok, tot in (K.rate(ping, a, b, i) for i in range(2))]
    bad = look()
    for n, *_ in cases:
        K.k("rollout", "undo", f"deploy/{n}")
    for n, *_ in cases:
        K.rollout(n)
    back = look()
    print("[退回去退了什麼] 新版本身沒壞，壞的是一起改的設定（ERROR=1）")
    for i, (n, text, *_) in enumerate(cases):
        print(f"  {pad(text, 28)}上新版 {bad[i]:>4.0%} 成功　undo 之後 {back[i]:>4.0%}")
    n, _, _, new = cases[1]
    create(app(n, env={"V": 2}, config=new))
    K.rollout(n)
    again = look()[1]
    print(f"  {pad('undo 之後，又有人套用原本那份檔案', 36)}{again:>4.0%}　版次紀錄：{'、'.join(ln.split()[0] for ln in K.k('rollout', 'history', f'deploy/{n}').splitlines()[2:])}")
    remove(*(c[0] for c in cases), pods=[ping])


if __name__ == "__main__":
    capacity()
    early = early_start()
    three_bad()
    early_end(*early)
    undo_config()
