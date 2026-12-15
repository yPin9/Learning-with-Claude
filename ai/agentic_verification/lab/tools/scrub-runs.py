"""清洗 lab/runs/ 底下凍結的 agent 輸出：移除帳號/工作階段識別欄位、把家目錄路徑換成 $HOME。

用法：python lab/tools/scrub-runs.py [--check] [章節目錄名 ...]
例：python lab/tools/scrub-runs.py ch32          只處理 runs/ch32（撰稿時一律指定自己的章節）
    python lab/tools/scrub-runs.py --check       檢查全部（主 session QA 用）
--check：只回報還有沒有沒清掉的東西，不改檔。寫檔用「暫存檔 + rename」原子替換，避免與其他程序同時寫入時損毀。
"""

import json
import os
import pathlib
import re
import sys

RUNS = pathlib.Path(__file__).resolve().parents[1] / "runs"
DROP = {"session_id", "uuid", "credential_expires_at", "request_id", "parent_uuid", "parentUuid", "sessionId", "requestId", "refused_user_message_uuid", "thread_id", "conversation_id"}
HOME = os.path.expanduser("~")
USER = os.path.basename(HOME)
PATTERNS = [re.escape(HOME), rf"-Users-{re.escape(USER)}-", re.escape(USER)]


def scrub(obj):
    if isinstance(obj, dict):
        return {k: ("<scrubbed>" if (k in DROP or k.lower().endswith("uuid")) else scrub(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v) for v in obj]
    if isinstance(obj, str):
        return obj.replace(HOME, "$HOME").replace(f"-Users-{USER}-", "-Users-USER-").replace(USER, "USER")
    return obj


KEYS = "|".join(sorted(DROP))
KV = re.compile(rf'("?(?:{KEYS})"?\s*[:=]\s*"?)([A-Za-z0-9_.:+-]{{6,}})')


def text_scrub(s: str) -> str:
    s = s.replace(HOME, "$HOME").replace(f"-Users-{USER}-", "-Users-USER-").replace(USER, "USER")
    return KV.sub(lambda m: m.group(1) + "<scrubbed>", s)


def dirty(s: str) -> bool:
    return any(re.search(p, s) for p in PATTERNS) or any(m.group(2) != "<scrubbed>" for m in KV.finditer(s))


check = "--check" in sys.argv
targets = [a for a in sys.argv[1:] if not a.startswith("--")]
roots = [RUNS / t for t in targets] if targets else [RUNS]
left = []
for f in sorted(p for r in roots for p in r.rglob("*")):
    if not f.is_file():
        continue
    raw = f.read_text(errors="ignore")
    if f.suffix == ".json":
        try:
            new = json.dumps(scrub(json.loads(raw)), ensure_ascii=False, indent=2) + "\n"
        except json.JSONDecodeError:
            new = text_scrub(raw)
    elif f.suffix == ".jsonl":
        out = []
        for line in raw.splitlines():
            try:
                out.append(json.dumps(scrub(json.loads(line)), ensure_ascii=False))
            except json.JSONDecodeError:
                out.append(text_scrub(line))
        new = "\n".join(out) + ("\n" if raw.endswith("\n") else "")
    else:
        new = text_scrub(raw)
    if check:
        if dirty(raw):
            left.append(str(f.relative_to(RUNS)))
    elif new != raw:
        tmp = f.with_name(f".{f.name}.scrub-tmp")
        tmp.write_text(new)
        os.replace(tmp, f)
        print("scrubbed", f.relative_to(RUNS))
if check:
    print("\n".join(left) or "clean")
    sys.exit(1 if left else 0)
