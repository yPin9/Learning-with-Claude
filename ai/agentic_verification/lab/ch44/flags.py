"""Ch 44：最小的 feature flag 機制（Hodgson 的 Toggle Router + Toggle Configuration 檔）。

設定檔（JSON），每個請求都重讀一次，所以改檔就生效、不用重啟：
  {"split_v2": {"percent": 10, "kill": false, "mirror": false}}
    percent  曝光比例 0–100：依使用者 id 分桶，同一個人每次落在同一桶（黏著）
    kill     kill switch：true 時不管 percent，一律走舊版
    mirror   是否把請求鏡像給「沒被選中」的那一版、比對回應（shadow traffic）

設計決定：
  - 分桶用 hashlib.sha256，不用內建 hash()：後者對字串每個行程隨機加鹽（PYTHONHASHSEED），重啟就換桶。
  - 雜湊時把 flag 名稱一起算進去：不同 flag 的 10% 不會永遠是同一批人。
  - 設定檔讀不到、壞掉、欄位型別不對 → 一律回「安全預設」（全走舊版、不鏡像），並回報原因。
"""

import hashlib
import json
import pathlib
import sys

SAFE_DEFAULT = {"percent": 0, "kill": False, "mirror": False}


def load(path: pathlib.Path, flag: str) -> tuple[dict, str]:
    """回傳 (設定, 狀態說明)。任何錯誤都退回安全預設。"""
    try:
        cfg = json.loads(path.read_text())[flag]
        ok = (isinstance(cfg.get("percent"), int) and 0 <= cfg["percent"] <= 100
              and isinstance(cfg.get("kill", False), bool) and isinstance(cfg.get("mirror", False), bool))
        if not ok:
            return SAFE_DEFAULT, f"invalid config for {flag!r}: {cfg}"
        return {**SAFE_DEFAULT, **cfg}, "ok"
    except (OSError, ValueError, KeyError, TypeError) as e:
        return SAFE_DEFAULT, f"{type(e).__name__}: {e}"


def bucket(flag: str, user: str) -> int:
    """0–99，同一個 (flag, user) 永遠同一個值。"""
    return int.from_bytes(hashlib.sha256(f"{flag}:{user}".encode()).digest()[:8], "big") % 100


def use_new(cfg: dict, flag: str, user: str) -> bool:
    return not cfg["kill"] and bucket(flag, user) < cfg["percent"]


def demo(tmp: pathlib.Path) -> None:
    users = [f"u{i:03d}" for i in range(200)]
    for pct in (5, 25, 50):
        on = {u for u in users if use_new({**SAFE_DEFAULT, "percent": pct}, "split_v2", u)}
        print(f"percent={pct:>2}: {len(on):>3}/200 人走新版", end="")
        if pct > 5:
            print(f"；前一階段的人全部還在：{prev <= on}", end="")
        print()
        prev = on
    other = {u for u in users if bucket("other_flag", u) < 25}
    same = {u for u in users if bucket("split_v2", u) < 25}
    print(f"另一個 flag 的 25% 和 split_v2 的 25% 重疊：{len(other & same)} 人（{len(same)} 人中）")
    f = tmp / "flags.json"
    for text in ('{"split_v2": {"percent": 50, "kill": true}}', '{"split_v2": {"percent": "50"}}', '{"split_v2": {"percent": 50,'):
        f.write_text(text)
        cfg, why = load(f, "split_v2")
        print(f"{text:<46} -> percent={cfg['percent']} kill={cfg['kill']}  ({why})")


if __name__ == "__main__":
    demo(pathlib.Path(sys.argv[1]))
