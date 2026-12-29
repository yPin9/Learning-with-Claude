"""把一座 1.36 的叢集搬到新開的 1.37：照檔案重建、找出檔案裡沒有的東西、量中斷多久。

    uv run python -m ch41.move         自己建、自己刪叢集，約兩分鐘；同一時間只有一座，所以中間一定會中斷。不在 run.sh 裡
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from ch36.kc import Kube, sh

HERE = Path(__file__).parent
IMAGES = {"1.36": "kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed",
          "1.37": "kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"}
KINDS = "deploy,svc,pdb,configmap,secret,cronjob,networkpolicy,hpa"
BUILTIN = {"ConfigMap/kube-root-ca.crt", "Service/kubernetes"}          # 每座叢集自己會有的


def up(name, version):
    r = subprocess.run(["bash", "cluster/up.sh", name], env={**os.environ, "KIND_IMAGE": IMAGES[version]}, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"叢集沒有建起來（{r.returncode}）：{r.stderr[-400:]}")
    print("  " + r.stdout.strip().splitlines()[-1])
    return Kube(name)


def down(name):
    sh("bash", "cluster/down.sh", name, timeout=120)


def inventory(K):
    """{種類/名稱: 內容}，只留下人寫的部分。"""
    out = {}
    for x in K.obj(KINDS)["items"]:
        key = f"{x['kind']}/{x['metadata']['name']}"
        if key not in BUILTIN:
            out[key] = x
    return out


def env_of(K, name):
    c = K.obj("deploy", name)["spec"]["template"]["spec"]["containers"][0]
    return sorted(e["name"] for e in c.get("env", []))


def hand_made(K):
    """這幾個月有人順手做、沒有寫回檔案的事。"""
    K.k("set", "env", "deploy/order", "SEAT_MAP_CACHE=on")
    K.k("create", "secret", "generic", "payment-key", "--from-literal=key=demo")
    K.k("create", "cronjob", "clean-holds", "--image=kaiyan/svc:v1", "--schedule=*/5 * * * *", "--", "true")
    K.rollout("order")


def main():
    old_name, new_name = "sre-ch41-old", "sre-ch41-new"
    print("[舊的叢集]")
    K = up(old_name, "1.36")
    try:
        K.k("apply", "-f", str(HERE / "app/kaiyan.yaml"))
        for n in ("order", "seat"):
            K.rollout(n)
        hand_made(K)
        have, env = inventory(K), env_of(K, "order")
        last = time.monotonic()
    finally:
        down(old_name)
    print("[新的叢集]")
    K = up(new_name, "1.37")
    try:
        K.k("apply", "-f", str(HERE / "app/kaiyan.yaml"))
        for n in ("order", "seat"):
            K.rollout(n)
        gone = time.monotonic() - last
        now = inventory(K)
        print("[照檔案重建之後，少了什麼]")
        for key in sorted(set(have) - set(now)):
            print(f"  {key}")
        for e in sorted(set(env) - set(env_of(K, "order"))):
            print(f"  Deployment/order 裡的環境變數 {e}")
        print(f"[中斷多久] 舊的刪掉到新的可以接客：約 {round(gone / 10) * 10} 秒，這段時間一筆都沒有人接")
    finally:
        down(new_name)


if __name__ == "__main__":
    sys.exit(main())
