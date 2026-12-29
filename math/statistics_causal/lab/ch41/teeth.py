"""檢查器有沒有牙齒：從填好的卡片出發，每次弄壞一處，都要變紅。"""
import copy
import json
import sys

from review import HERE, problems, verdict

good = json.loads((HERE / "4-batching.json").read_text(encoding="utf-8"))
put = lambda q, **k: lambda c: c["answers"][q].update(k)
BREAK = {"漏答一題": lambda c: c["answers"].pop("B3"), "答「已考慮」": put("C4", answer="已考慮"), "只抄題目不答": put("A3", answer="是"),
         "說過了但沒出處": put("C1", source=""), "打平點沒有數字": put("A1", answer="決定要不要全台上線，要比舊法快才值得"),
         "沒有垮掉的故事": put("C2", answer="要相信抽籤沒有壞，已經查過人數"), "判定亂填": put("B1", mark="maybe")}
miss = [n for n, do in BREAK.items() if not (do(c := copy.deepcopy(good)) or True) or not problems(c)]
soft = copy.deepcopy(good); soft["answers"]["C1"]["mark"] = "ask"
if verdict(soft)[0] != "退回": miss.append("必過題寫「要問」卻放行")
if problems(good): miss.append("原卡就沒過")
print(f"弄壞 {len(BREAK) + 1} 種，抓到 {len(BREAK) + 1 - len(miss)} 種")
if miss: print("沒抓到：" + "、".join(miss)); sys.exit(1)
