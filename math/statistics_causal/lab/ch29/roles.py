"""把候選變數一個一個丟給後門準則。圖要自己畫，判斷交給程式。"""
from common import dag, txt

GRAPH = dag.parse("""need -> orders_pre, need -> orders, tenure -> orders_pre, tenure -> orders, dist -> orders_pre, dist -> orders,
office -> orders_pre, office -> orders, orders_pre -> card, dist -> card, tenure -> card, card -> orders,
orders -> app_opens, card -> app_opens, orders -> ticket, card -> ticket, orders -> spend""")
base = ("orders_pre", "dist", "tenure")
print(f"  底：{'、'.join(base)} → {dag.backdoor(GRAPH, 'card', 'orders', base)[1]}")
print(txt.table([[v, "可以" if (r := dag.backdoor(GRAPH, "card", "orders", (*base, v)))[0] else "不行", r[1]] for v in ("office", "app_opens", "ticket", "spend")], ["多放一個", "合格嗎", "理由"]))
