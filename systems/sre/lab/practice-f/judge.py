"""練習 F 的判定：看規則、算 SLI。不碰叢集，所以可以用假資料測它（見 selftest.py）。"""
EVERY, GOAL = 0.125, 0.99                                               # 每幾秒送一筆；SLI 的底線
LAST = "座位服務全部變慢"                                                 # 這一段下單一定失敗，只看「我的票」
FIXED = {"order": {"name": "order", "boot": "6", "work-ms": "20", "down": "http://seat/"},
         "seat": {"name": "seat", "boot": "6", "work-ms": "30"}}
FREE = {"workers", "queue", "drain", "down-timeout", "down-retries"}


def flags(args):
    """["--a=1", "--b", "2"] → {"a": "1", "b": "2"}。重複的參數以最後一個為準，和程式一樣。"""
    out, xs = {}, list(args)
    while xs:
        x = xs.pop(0)
        if not x.startswith("--"):
            return {"讀不懂": x}
        k, eq, v = x[2:].partition("=")
        out[k] = v if eq else (xs.pop(0) if xs else "")
    return out


def cpu(x):
    x = str(x)
    return float(x[:-1]) / 1000 if x.endswith("m") else float(x)


def rules(items):
    """不能靠換程式、加很多機器過關。回傳違反的規則。"""
    out, by, total = [], {}, 0.0
    for x in items:
        by[x["kind"], x["metadata"]["name"]] = x
        if x["kind"] not in ("Deployment", "Service", "PodDisruptionBudget", "ConfigMap"):
            out.append(f"只能用 Deployment、Service、PodDisruptionBudget、ConfigMap，不能有 {x['kind']}")
    for n, fixed in FIXED.items():
        if ("Service", n) not in by:
            out.append(f"少了 Service {n}")
        if ("Deployment", n) not in by:
            out.append(f"少了 Deployment {n}")
            continue
        s = by["Deployment", n]["spec"]
        pod, copies = s["template"]["spec"], s.get("replicas", 1)
        if not 1 <= copies <= 4:
            out.append(f"{n} 要 1 到 4 份，你寫 {copies}")
        if s["template"]["metadata"].get("labels", {}).get("app") != n:
            out.append(f"{n} 的 Pod 要有標籤 app={n}")
        if len(pod["containers"]) != 1 or pod.get("initContainers"):
            out.append(f"{n} 只能有一個容器")
        c = pod["containers"][0]
        if c["image"] != "kaiyan/svc:v1" or c.get("command"):
            out.append(f"{n} 的程式不能換")
        got = flags(c.get("args", []))
        for k in FIXED[n]:
            if got.get(k) != fixed[k]:
                out.append(f"{n} 的 --{k} 要是 {fixed[k]}，那是程式本身")
        if extra := set(got) - set(fixed) - FREE:
            out.append(f"{n} 不能加參數 {sorted(extra)}")
        r = c.get("resources", {})
        if "cpu" not in r.get("requests", {}) or "memory" not in r.get("limits", {}):
            out.append(f"{n} 要寫 CPU 請求和記憶體上限")
        else:
            total += cpu(r["requests"]["cpu"]) * copies
    if total > 1:
        out.append(f"CPU 請求合計 {total:.2f} 顆，上限 1 顆")
    return out


def judge(phase, rows, events, restarts):
    """phase：{段名: (起, 訖)}；rows：[(時刻, 下單成功, 我的票成功)]。回傳 (0／1／2, 要印的行)。"""
    if not phase or LAST not in phase:
        return 2, ["考驗沒有跑完，沒有結果"]
    lines, bad, sums, holes = [], list(events), {"下單": [0, 0], "我的票": [0, 0]}, []
    for name, (a, b) in phase.items():
        xs = [r for r in rows if a <= r[0] < b]
        if len(xs) < 0.7 * (b - a) / EVERY:
            holes.append(f"「{name}」只量到 {len(xs)} 筆，應該有 {(b - a) / EVERY:.0f} 筆左右")
            continue
        cells = []
        for i, j in ((1, "下單"), (2, "我的票")):
            ok = sum(r[i] for r in xs)
            if name == LAST and j == "下單":
                cells.append(f"{j} （不計，{ok / len(xs):.0%}）")
                continue
            sums[j][0] += ok
            sums[j][1] += len(xs)
            cells.append(f"{j} 失敗 {len(xs) - ok}/{len(xs)}")
        lines.append(f"{name}：" + "　".join(cells))
    if holes:
        return 2, holes
    if restarts:
        bad.append(f"座位服務變慢時，訂單服務被重啟 {restarts} 次")
    total = []
    for j, (ok, n) in sums.items():
        sli = ok / n
        total.append(f"{j} {sli:.2%}（{ok}/{n}）")
        if sli < GOAL:
            bad.append(f"{j}的 SLI 是 {sli:.2%}，低於 {GOAL:.0%}")
    return (1 if bad else 0), lines + ["全程 SLI：" + "　".join(total)] + [f"✗ {b}" for b in bad]
