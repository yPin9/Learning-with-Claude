"""從你的 model.json 畫出要貼進設計文件的那張圖。用法：python practice-e/draw.py 你的資料夾
格式同 ch33/model.json，另外多一塊 view：question（圖要回答的問題）、reader、show（畫哪幾塊）、stop（問哪幾塊停住）。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")
from ch33.model import waiting_on


def draw(m):
    v, e = m["view"], m["elements"]; name = lambda k: e[k]["name"]
    out = [f"【{v['question']}】 讀者：{v['reader']}；核對日期 {m['checked']}", "圖例：[ ]＝一個程式或一個存資料的地方；─▶＝要等對方；┄▶＝不等"]
    for k in v["show"]:
        out.append(f"  [{name(k)}] {e[k]['does']}" + (f"（{e[k]['tech']}）" if e[k].get("tech") else ""))
        out += [f"      {'─▶' if x['waits'] else '┄▶'} {name(x['to'])}：{x['says']}" for x in m["lines"] if x["from"] == k]
    out.append("  停住的話，誰跟著停（資料變舊不算）：")
    out += [f"      {name(k)} → {'、'.join(name(h) for h in waiting_on(m, k) if e[h]['kind'] != '人') or '沒有程式'}" for k in v["stop"]]
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit("用法：python practice-e/draw.py 你的資料夾")
    print(draw(json.loads((Path(sys.argv[1]) / "model.json").read_text("utf-8"))))
