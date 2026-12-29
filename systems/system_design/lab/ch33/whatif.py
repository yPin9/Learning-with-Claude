"""把匯入和通知拆開之後，誰會跟著停？只改模型，不改 ch33/model.json。"""
import copy
import sys

sys.path.insert(0, ".")
from ch33 import model

m = copy.deepcopy(model.load())
m["lines"] = [x for x in m["lines"] if (x["from"], x["to"]) != ("importer", "channels")]
m["elements"]["sender"] = {"name": "通知程序", "kind": "程式", "tech": "Python", "does": "取出待送的通知並送出", "zone": "可用區 A"}
m["lines"] += [{"from": "sender", "to": "db", "says": "取一則待送的通知", "how": "SQL", "waits": True},
               {"from": "sender", "to": "channels", "says": "送出並等回覆", "how": "HTTPS", "waits": True}]
assert not model.check(m).bad
for target in ("channels", "db"):
    print(f"{model.load()['elements'][target]['name']}停住：現況", model.waiting_on(model.load(), target), "→ 拆開後", model.waiting_on(m, target))
