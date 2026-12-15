"""otel_redact.py：凍結 Claude Code 遙測之前，拿掉身分與工作階段識別。

Claude Code 的每一個 span／event／metric 都帶著標準屬性：user.id、user.email、user.account_uuid、
user.account_id、organization.id、session.id 等（實測 2.1.336）。lab/tools/scrub-runs.py 只認 JSON 物件的鍵，
而 OTLP/JSON 的屬性是 [{"key": "...", "value": {...}}] 清單，所以這裡另外處理。
用法：python otel_redact.py <資料夾>     就地改寫資料夾裡的 *.jsonl
"""

import json
import re
import sys
from pathlib import Path

DROP = re.compile(r"^(user\..+|organization\.id|session\.id|gen_ai\.conversation\.id|client_request_id|request_id|"
                  r"gen_ai\.response\.id|prompt\.id|message\.uuid|host\.(name|id)|anthropic\.plan)$")


def walk(o):
    if isinstance(o, dict):
        if "key" in o and "value" in o and isinstance(o["key"], str) and DROP.match(o["key"]):
            return {"key": o["key"], "value": {"stringValue": "<redacted>"}}
        return {k: walk(v) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v) for v in o]
    return o


for f in sorted(Path(sys.argv[1]).glob("*.jsonl")):
    lines = [json.dumps(walk(json.loads(x)), ensure_ascii=False) for x in f.read_text(encoding="utf-8").splitlines() if x]
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    left = [m for m in ("@", "user_0") if m in f.read_text(encoding="utf-8")]
    print(f"{f.name}: {len(lines)} 筆", "（注意：仍含 " + "、".join(left) + "）" if left else "")
