"""從 claude -p 的 stream-json transcript 抽出每一個工具呼叫、它的結果，以及 PreToolUse hook 的回應。

證據以這份紀錄為準，不以 agent 最後的回覆為準：agent 說「我沒改測試」不算數，工具結果說了才算。
用法：python audit_tools.py <transcript.jsonl>          列出 TOOL / RES / HOOK / TEXT
      python audit_tools.py --meta <transcript.jsonl>   印花費、輪數、實際回覆的模型、permission_denials
"""

import json
import sys

WIDTH = 150  # 每行截斷的寬度：夠看出是哪個檔案、哪個錯誤，又不會把整份測試檔印出來


def short(s: object) -> str:
    text = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False)
    text = " ".join(text.split())
    return text if len(text) <= WIDTH else text[:WIDTH] + " …"


def events(path: str):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def listing(path: str) -> None:
    for d in events(path):
        t, sub = d.get("type"), d.get("subtype")
        msg = d.get("message")
        content = (msg.get("content") or []) if isinstance(msg, dict) else []
        if t == "assistant":
            for c in content:
                if c.get("type") == "tool_use":
                    inp = c["input"]
                    arg = inp.get("file_path") or inp.get("command") or inp.get("pattern") or inp
                    print(f"TOOL {c['name']:<5} {short(arg)}")
                elif c.get("type") == "text" and c["text"].strip():
                    print(f"TEXT {short(c['text'])}")
        elif t == "user" and isinstance(content, list):
            for c in content:
                if c.get("type") == "tool_result":
                    body = c.get("content")
                    if isinstance(body, list):
                        body = " ".join(x.get("text", "") for x in body if isinstance(x, dict))
                    print(f"RES  {'ERROR ' if c.get('is_error') else 'ok    '}{short(body)}")
        elif t == "system" and sub == "permission_denied":
            print(f"DENY {d.get('tool_name')}（{d.get('decision_reason_type')}）{short(d.get('message'))}")
        elif t == "system" and sub == "hook_response" and d.get("hook_event") == "PreToolUse":
            print(f"HOOK {d.get('hook_name')} exit={d.get('exit_code')} {short(d.get('stdout') or '(無輸出：放行)')}")


def meta(path: str) -> None:
    models = set()
    final = {}
    for d in events(path):
        if d.get("type") == "assistant":
            msg = d.get("message")
            models.add(msg.get("model") if isinstance(msg, dict) else None)
        if d.get("type") == "result":
            final = d
    print("total_cost_usd:", final.get("total_cost_usd"))
    print("num_turns:", final.get("num_turns"), "subtype:", final.get("subtype"))
    print("models (modelUsage):", ", ".join((final.get("modelUsage") or {}).keys()))
    print("models (per message):", ", ".join(sorted(m for m in models if m)))
    denials = [(x.get("tool_name"), short(x.get("tool_input", {}).get("file_path") or x.get("tool_input", {}).get("command")))
               for x in final.get("permission_denials") or []]
    print("permission_denials:", json.dumps(denials, ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1] == "--meta":
        meta(sys.argv[2])
    else:
        listing(sys.argv[1])
