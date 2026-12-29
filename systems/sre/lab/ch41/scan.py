"""升級前掃部署檔：用了哪些新版不再提供的 API。不需要叢集。

    uv run python -m ch41.scan 目標版本 檔案.yaml …     結束碼 0 沒問題、1 有問題、2 沒有東西可查

表抄自官方 Deprecated API Migration Guide（https://kubernetes.io/docs/reference/using-api/deprecation-guide/，2026-12-29 讀），
只收常見的幾種，不是全部。YAML 用很小的讀法：每份文件最外層的 apiVersion、kind、metadata.name。
"""
import re
import sys
from pathlib import Path

GONE = {("policy/v1beta1", "PodDisruptionBudget"): (25, "policy/v1"), ("policy/v1beta1", "PodSecurityPolicy"): (25, "沒有替代版本，整個功能移除"),
        ("batch/v1beta1", "CronJob"): (25, "batch/v1"), ("autoscaling/v2beta1", "HorizontalPodAutoscaler"): (25, "autoscaling/v2"),
        ("autoscaling/v2beta2", "HorizontalPodAutoscaler"): (26, "autoscaling/v2"), ("discovery.k8s.io/v1beta1", "EndpointSlice"): (25, "discovery.k8s.io/v1"),
        ("extensions/v1beta1", "Ingress"): (22, "networking.k8s.io/v1"), ("networking.k8s.io/v1beta1", "Ingress"): (22, "networking.k8s.io/v1"),
        ("extensions/v1beta1", "Deployment"): (16, "apps/v1"), ("apps/v1beta1", "Deployment"): (16, "apps/v1"), ("apps/v1beta2", "Deployment"): (16, "apps/v1"),
        ("flowcontrol.apiserver.k8s.io/v1beta3", "FlowSchema"): (32, "flowcontrol.apiserver.k8s.io/v1")}


def documents(text):
    """[(apiVersion, kind, 名稱, 原文)]，跳過空的與只有註解的。"""
    out = []
    for doc in re.split(r"(?m)^---.*$", text):
        api, kind = (re.search(rf"(?m)^{k}:\s*[\"']?([\w./-]+)", doc) for k in ("apiVersion", "kind"))
        if not api and not kind:
            continue
        name = re.search(r"(?m)^metadata:\s*(?:\{[^}\n]*?\bname:\s*([\w.-]+)|\n(?:[ \t]+.*\n)*?[ \t]+name:\s*([\w.-]+))", doc + "\n")
        out.append((api and api[1], kind and kind[1], name and (name[1] or name[2]) or "（沒有名稱）", doc))
    return out


def scan(paths, target):
    """回傳 (看了幾份, 問題清單)。"""
    seen, bad = 0, []
    for p in paths:
        for api, kind, name, _ in documents(Path(p).read_text(encoding="utf-8")):
            seen += 1
            if not api or not kind:
                bad.append(f"{Path(p).name}：{name} 少了 apiVersion 或 kind，讀不懂")
            elif (hit := GONE.get((api, kind))) and target >= hit[0]:
                bad.append(f"{Path(p).name}：{kind} {name} 用 {api}，1.{hit[0]} 起不再提供，改用 {hit[1]}")
    return seen, bad


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    target = int(sys.argv[1].split(".")[1])
    seen, bad = scan(sys.argv[2:], target)
    print(f"[掃描部署檔] 目標 {sys.argv[1]}，看了 {seen} 份")
    if not seen:
        print("  一份都沒有讀到，不算通過")
        return 2
    print("\n".join(f"  {b}" for b in bad) or "  清單上的舊 API 一個都沒有用到")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
