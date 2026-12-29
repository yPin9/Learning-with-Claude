"""逾時組合檢查器：外層等得比內層短，內層的努力就沒有人要。

uv run python -m ch22.budget            檢查兩組設定並印出結果
uv run python -m ch22.budget 檔案.json   檢查自己的設定；有問題以 1 結束，沒有任何一層以 2 結束
"""
import json
import sys

# 由外到內。own 是這一層自己做事要的秒數；timeout 是等下一層一次等多久；tries 是總共試幾次；wait 是兩次之間等多久
NOW = {"patience": 8, "layers": [
    {"name": "入口", "own": 0.0, "timeout": 3.0, "tries": 3, "wait": 0},
    {"name": "訂單服務", "own": 0.1, "timeout": 1.0, "tries": 3, "wait": 0},
    {"name": "座位服務", "own": 0.5}]}
FIXED = {"patience": 8, "layers": [
    {"name": "入口", "own": 0.0, "timeout": 2.5, "tries": 1, "wait": 0},
    {"name": "訂單服務", "own": 0.1, "timeout": 1.0, "tries": 2, "wait": 0.1},
    {"name": "座位服務", "own": 0.5}]}


def worst(layer):
    """這一層最久要多久才會給上一層一個答案。最內層沒有 timeout，用它自己的 p99.9。"""
    if "tries" not in layer:
        return layer["own"]
    if not layer.get("timeout"):
        return float("inf")
    return layer["own"] + layer["tries"] * layer["timeout"] + (layer["tries"] - 1) * layer.get("wait", 0)


def check(conf):
    layers = conf["layers"]
    if len(layers) < 2:
        raise SystemExit(2)
    bad = []
    for outer, inner in zip(layers, layers[1:]):
        t, need = outer.get("timeout"), worst(inner)
        if not t:
            bad.append(f"{outer['name']}沒有設逾時：{inner['name']}卡住時會一直等下去")
        elif need == float("inf"):
            bad.append(f"{outer['name']}會等 {t:g} 秒，但{inner['name']}可能永遠不回答")
        elif t <= need:
            bad.append(f"{outer['name']}只等 {t:g} 秒，{inner['name']}最久要 {need:.4g} 秒才回答：內外顛倒")
    total = worst(layers[0])
    if total > conf["patience"]:
        bad.append(f"{layers[0]['name']}最久要 {total:.4g} 秒才回答，使用者只等 {conf['patience']:g} 秒")
    return total, bad


def show(title, conf):
    total, bad = check(conf)
    print(f"[{title}] 最久 {total:.4g} 秒後給使用者答案")
    for b in bad:
        print(f"  問題  {b}")
    if not bad:
        print("  每一層都等得到下一層的答案")
    return len(bad)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(1 if show(sys.argv[1], json.load(open(sys.argv[1], encoding="utf-8"))) else 0)
    n = show("開演現在的設定", NOW)
    m = show("修正後", FIXED)
    broken = json.loads(json.dumps(FIXED))
    del broken["layers"][1]["timeout"]
    k = show("修正後，但有人刪掉訂單服務的逾時", broken)
    assert n and not m and k, "檢查器應該抓到第一組與第三組，放過第二組"
