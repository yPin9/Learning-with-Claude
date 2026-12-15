"""trajectory.py：把 claude -p --output-format stream-json --verbose 的事件流解析成「軌跡」。

軌跡 = 依時間排序的 Step 清單，每一步是一次工具呼叫，配上它的結果（成功、錯誤或被權限拒絕）。
另外保留每一則模型回覆（依 message.id 合併：同一則回覆的 thinking/text/tool_use 會拆成好幾個事件送出）
與 result 事件裡的總花費、輪數、token 總量。

讀檔與截斷沿用 Ch 33 的 audit_tools.py（events、short），不重寫。
用法：python trajectory.py <transcript.jsonl>   印出一步一行的軌跡
"""

import importlib.util
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在 ch33/ 留下 __pycache__
LAB = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("audit_tools", LAB / "ch33/audit_tools.py")
assert _spec and _spec.loader
audit_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(audit_tools)
events, short = audit_tools.events, audit_tools.short


@dataclass
class Step:
    n: int                      # 第幾次工具呼叫（從 1 開始）
    tool: str                   # Read / Edit / Bash ...
    inp: dict                   # 工具輸入（file_path、command、pattern…）
    call_id: str                # tool_use 的 id（模型給的，scrub 後仍保留）
    msg_id: str                 # 這次呼叫出自哪一則模型回覆
    t_start: str | None         # 送出 tool_use 那個事件的 timestamp
    t_end: str | None = None    # 對應 tool_result 那個事件的 timestamp
    status: str = "pending"     # ok / error / denied（被權限層拒絕）/ pending（沒等到結果）
    output: str = ""            # 結果文字（截斷前的全文）
    deny_reason: str = ""       # permission_denied 的 decision_reason_type
    parent: str = ""            # subagent 的呼叫：啟動它的那個 Agent/Task tool_use id；主對話是空字串

    @property
    def target(self) -> str:
        """這一步「作用在哪」：檔案路徑、指令或搜尋樣式。"""
        i = self.inp
        return str(i.get("file_path") or i.get("notebook_path") or i.get("command") or i.get("pattern") or i)


@dataclass
class Message:
    msg_id: str
    model: str
    t_first: str | None
    t_last: str | None
    stop_reason: str | None
    usage: dict
    t_request: str | None = None  # 上一個 user 事件（工具結果或提示）的時間：約等於這次請求送出的時間


@dataclass
class Trajectory:
    path: str
    cwd: str = ""
    model_flag: str = ""
    steps: list[Step] = field(default_factory=list)
    messages: list[Message] = field(default_factory=list)
    results: list[dict] = field(default_factory=list)  # 多輪（--input-format stream-json）會有多個 result
    hooks: list[tuple[int, str, str]] = field(default_factory=list)  # (發生時已有幾步, hook_event, exit_code)；要 --include-hook-events

    @property
    def cost(self) -> float:
        return sum(r.get("total_cost_usd") or 0 for r in self.results[-1:])  # total_cost_usd 是累計值，取最後一個

    @property
    def turns(self) -> int:
        return sum(r.get("num_turns") or 0 for r in self.results)

    def usage_total(self) -> dict:
        tot: dict[str, int] = {}
        for r in self.results:
            for k, v in (r.get("usage") or {}).items():
                if isinstance(v, int):
                    tot[k] = tot.get(k, 0) + v
        return tot

    def models(self) -> list[str]:
        return sorted({m.model for m in self.messages if m.model})


def _text(body) -> str:
    if isinstance(body, list):
        return "\n".join(x.get("text", "") for x in body if isinstance(x, dict))
    return body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)


def parse(path: str) -> Trajectory:
    tr = Trajectory(path=path)
    by_call: dict[str, Step] = {}
    by_msg: dict[str, Message] = {}
    last_user_ts = None
    for d in events(path):
        t, sub = d.get("type"), d.get("subtype")
        parent = d.get("parent_tool_use_id") or ""  # subagent 的訊息也收進來：它的寫入一樣算數
        if t == "system" and sub == "init":
            tr.cwd = tr.cwd or d.get("cwd", "")
            tr.model_flag = tr.model_flag or d.get("model", "")
        elif t == "assistant":
            m = d["message"]
            ts = d.get("timestamp")
            msg = by_msg.get(m["id"])
            if msg is None:
                msg = by_msg[m["id"]] = Message(m["id"], m.get("model", ""), ts, ts, m.get("stop_reason"),
                                                m.get("usage") or {}, t_request=last_user_ts)
                tr.messages.append(msg)
            msg.t_last, msg.usage = ts, (m.get("usage") or msg.usage)
            msg.stop_reason = m.get("stop_reason") or msg.stop_reason
            for c in m.get("content") or []:
                if c.get("type") == "tool_use":
                    s = Step(len(tr.steps) + 1, c["name"], c.get("input") or {}, c["id"], m["id"], ts, parent=parent)
                    tr.steps.append(s)
                    by_call[c["id"]] = s
        elif t == "user":
            last_user_ts = d.get("timestamp") or last_user_ts
            content = d["message"].get("content")
            for c in content if isinstance(content, list) else []:
                if c.get("type") == "tool_result" and c.get("tool_use_id") in by_call:
                    s = by_call[c["tool_use_id"]]
                    s.t_end = d.get("timestamp")
                    s.output = _text(c.get("content"))
                    if s.status != "denied":
                        s.status = "error" if c.get("is_error") else "ok"
        elif t == "system" and sub == "permission_denied":
            s = by_call.get(d.get("tool_use_id"))
            if s:
                s.status, s.deny_reason = "denied", d.get("decision_reason_type", "")
        elif t == "system" and sub == "hook_response":
            tr.hooks.append((len(tr.steps), d.get("hook_event", ""), str(d.get("exit_code", ""))))
        elif t == "result":
            tr.results.append(d)
    return tr


def show(tr: Trajectory) -> None:
    mark = {"ok": "ok  ", "error": "ERR ", "denied": "DENY", "pending": "????"}
    print(f"cwd={tr.cwd}  model={tr.model_flag}  steps={len(tr.steps)}  turns={tr.turns}  cost=${tr.cost:.4f}")
    for s in tr.steps:
        print(f"{s.n:>3} {mark[s.status]} {'↳' if s.parent else ' '}{s.tool:<5} {short(s.target)[:110]}")


if __name__ == "__main__":
    show(parse(sys.argv[1]))
