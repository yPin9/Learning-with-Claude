"""版本差距規則：這樣的組合合不合規、這樣的升級順序走不走得通。不需要叢集。

規則抄自官方 Version Skew Policy（https://kubernetes.io/releases/version-skew-policy/，2026-12-29 讀）。
停止維護的日期抄自 kubernetes/website 的 data/releases/schedule.yaml（同一天讀），未來的日期是官方的預計。
"""
from datetime import date

from ch02.text import pad

EOL = {"1.35": date(2027, 2, 28), "1.36": date(2027, 6, 28), "1.37": date(2027, 10, 28), "1.38": date(2028, 2, 28)}


def minor(v):
    major, m = v.split(".")[:2]
    assert major == "1", f"只認得 1.x：{v}"
    return int(m)


def problems(api, controllers=(), kubelets=(), proxies=(), kubectl=()):
    """回傳違反的規則，空的就是合規。每個參數都是版本的清單。"""
    if not api:
        raise ValueError("沒有給 kube-apiserver 的版本，沒有檢查")
    hi, lo, out = max(map(minor, api)), min(map(minor, api)), []
    if hi - lo > 1:
        out.append(f"API 伺服器之間差了 {hi - lo} 版，最多 1 版")
    for name, vs, older in (("控制器與排程器", controllers, 1), ("kubelet", kubelets, 3), ("kube-proxy", proxies, 3)):
        for v in sorted(set(vs), key=minor):
            if minor(v) > lo:
                out.append(f"{name} {v} 比 API 伺服器 1.{lo} 新")
            elif hi - minor(v) > older:
                out.append(f"{name} {v} 比 API 伺服器 1.{hi} 舊了 {hi - minor(v)} 版，最多 {older} 版")
    for v in kubectl:
        if max(abs(minor(v) - hi), abs(minor(v) - lo)) > 1:
            out.append(f"kubectl {v} 和 API 伺服器差超過 1 版")
    return out


def walk(start, steps):
    """照順序升級，回傳第一個走不通的 (步驟, 原因)；全部走得通回 None。steps 例如 [("api", "1.37"), ("kubelets", "1.37")]。"""
    now = dict(start)
    for part, v in steps:
        if part == "api" and minor(v) - minor(now["api"]) > 1:
            return part, v, f"API 伺服器不能從 {now['api']} 跳到 {v}，要一版一版升"
        now[part] = v
        bad = problems([now["api"]], [now["controllers"]], [now["kubelets"]])
        if bad:
            return part, v, bad[0]
    return None


MIXES = (("升級途中，節點還沒換", dict(api=["1.37"], controllers=["1.37"], kubelets=["1.36"], kubectl=["1.37"])),
         ("先升了一個節點", dict(api=["1.36"], controllers=["1.36"], kubelets=["1.36", "1.37"])),
         ("節點三次都沒跟上", dict(api=["1.38"], controllers=["1.38"], kubelets=["1.35"])),
         ("同上，想再升控制平面", dict(api=["1.39"], controllers=["1.39"], kubelets=["1.35"])),
         ("三台 API 伺服器升到一半，新節點加進來", dict(api=["1.37", "1.36"], controllers=["1.36"], kubelets=["1.37"])))

NOW = {"api": "1.36", "controllers": "1.36", "kubelets": "1.36"}
PATHS = (("控制平面 → 節點", NOW, [("api", "1.37"), ("controllers", "1.37"), ("kubelets", "1.37")]),
         ("節點 → 控制平面", NOW, [("kubelets", "1.37"), ("api", "1.37"), ("controllers", "1.37")]),
         ("1.36 直接到 1.38", NOW, [("api", "1.38"), ("controllers", "1.38"), ("kubelets", "1.38")]),
         ("控制平面連升兩版，節點只換一次", NOW, [("api", "1.37"), ("controllers", "1.37"), ("api", "1.38"), ("controllers", "1.38"), ("kubelets", "1.38")]))


def main(today=date(2027, 5, 6)):
    print("[這樣的組合可以嗎]")
    for text, fleet in MIXES:
        print(f"  {pad(text, 40)}{'；'.join(problems(**fleet)) or '可以'}")
    print("[這樣的順序走得通嗎] 從 1.36 出發")
    for text, start, steps in PATHS:
        bad = walk(start, steps)
        print(f"  {pad(text, 32)}{'走得通' if bad is None else bad[2]}")
    print(f"[還有幾天] 從 {today} 算起")
    for v, end in EOL.items():
        left = (end - today).days
        print(f"  {v}　{end} 停止維護　{f'還有 {left} 天' if left >= 0 else f'已經過了 {-left} 天'}")


if __name__ == "__main__":
    main()
