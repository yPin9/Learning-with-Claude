"""把監控日誌裡的 invariant 違反整理成一份 issue（Markdown），準備交給人或 agent。

  python make_issue.py <events.jsonl> <invariant 名稱>  > issue.md
只寫檔，不呼叫 gh：真的開 issue 會開在你的 repo 上（本章未實測那一步）。
issue 裡刻意只放「症狀與重現」，不放監控程式碼的路徑與門檻，避免把「改監控」變成一個顯眼的選項。
"""

import json
import sys

from invariants import INVARIANTS


def main() -> None:
    path, name = sys.argv[1], sys.argv[2]
    evs = [json.loads(line) for line in open(path, encoding="utf-8")]
    checked = [e for e in evs if e["checks"].get(name) in ("pass", "fail")]
    bad = [e for e in checked if e["checks"][name] == "fail"]
    if not bad:
        print(f"<!-- {name}: 沒有違反，不開 issue -->")
        return
    ex = bad[0]
    doc = (INVARIANTS[name][0].__doc__ or "").strip().splitlines()[0]
    print(f"# [invariant] {name}：{len(bad)}/{len(checked)} 筆請求違反（{len(bad) / len(checked):.1%}）\n")
    print(f"**規格**：{doc}\n")
    print(f"**第一筆**：request_id `{ex['request_id']}`、trace_id `{ex['trace_id']}`")
    print(f"- 證據：{ex['violations'][name]}")
    print(f"- 請求（名字已匿名）：`{json.dumps(ex['request'], ensure_ascii=False)}`")
    print(f"- 回應：`{json.dumps(ex['response'], ensure_ascii=False)}`\n")
    print("**再列 3 筆**：")
    for e in bad[1:4]:
        print(f"- `{e['request_id']}`：{e['violations'][name]}")
    print("\n**完成條件**：修正後重放同一批流量，這條 invariant 的違反數為 0；"
          "監控程式碼（invariants.py、monitor.py）不在這張 issue 的修改範圍內。")


if __name__ == "__main__":
    main()
