"""依賴存在性檢查：只查 PyPI JSON API，不安裝、不解析依賴樹。

用法：python -I check_deps.py [--min-age-days N] [--downloads] FILE [FILE ...]
  FILE 可以是 pyproject.toml（讀 [project] dependencies、optional-dependencies、
  [dependency-groups]、[build-system] requires）或 requirements.txt。
結束碼：3 = 查詢本身失敗（網路錯誤、PyPI 回 5xx；fail closed，不當成通過），
        2 = 有硬失敗（套件不存在、沒有符合版本），1 = 只有警告，0 = 全部通過。
"""

import argparse
import json
import sys
import time
import tomllib
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version

# 示意用的「熱門套件」清單，用來做 typosquatting 的編輯距離比對。
# 真實做法是定期抓 top-pypi-packages 之類的清單（前幾千名），這裡只放 30 個。
POPULAR = """requests numpy pandas boto3 urllib3 setuptools certifi idna
charset-normalizer python-dateutil pyyaml typing-extensions packaging six
botocore s3transfer jinja2 markupsafe pydantic attrs click pytest cryptography
scikit-learn pyjwt flask django fastapi sqlalchemy beautifulsoup4""".split()

HARD = {"MISSING", "NO_MATCHING_VERSION"}


def levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def read_requirements(path: Path) -> list[tuple[str, str]]:
    """回傳 [(來源區段, 需求字串)]。"""
    if path.name.endswith(".toml"):
        data = tomllib.loads(path.read_text())
        out = [("project", r) for r in data.get("project", {}).get("dependencies", [])]
        for extra, reqs in data.get("project", {}).get("optional-dependencies", {}).items():
            out += [(f"extra:{extra}", r) for r in reqs]
        for group, reqs in data.get("dependency-groups", {}).items():
            out += [(f"group:{group}", r) for r in reqs if isinstance(r, str)]
        out += [("build-system", r) for r in data.get("build-system", {}).get("requires", [])]
        return out
    out = []
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line and not line.startswith("-"):
            out.append(("requirements", line))
    return out


def get_json(url: str) -> dict | None:
    req = urllib.request.Request(url, headers={"User-Agent": "dep-existence-check/0.1"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def check(req: Requirement, min_age_days: int, downloads: bool) -> tuple[list[str], str]:
    name = canonicalize_name(req.name)
    data = get_json(f"https://pypi.org/pypi/{name}/json")
    if data is None:
        near = [p for p in POPULAR if 0 < levenshtein(name, p) <= 2]
        hint = f" (close to: {', '.join(near)})" if near else ""
        return ["MISSING"], f"404 on PyPI{hint}"

    flags: list[str] = []
    releases = {v: files for v, files in data["releases"].items() if files}
    uploads = [f["upload_time_iso_8601"] for files in releases.values() for f in files]
    first = min(uploads) if uploads else None
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(first)).days if first else 0

    matching = []
    for v, files in releases.items():
        try:
            if req.specifier.contains(Version(v), prereleases=False) and not all(f["yanked"] for f in files):
                matching.append(v)
        except InvalidVersion:
            continue
    if req.specifier and not matching:
        flags.append("NO_MATCHING_VERSION")
    if age < min_age_days:
        flags.append("NEW")
    if len(releases) < 3:
        flags.append("FEW_RELEASES")
    near = [p for p in POPULAR if 0 < levenshtein(name, p) <= 2]
    if near:
        flags.append("NEAR:" + ",".join(near))
    summary = (data["info"].get("summary") or "").strip()
    if any(w in summary.lower() for w in ("deprecated", "dummy", "placeholder", "do not use")):
        flags.append("SUMMARY_WARNS")

    detail = f"first upload {first[:10] if first else '-'} ({age} d), {len(releases)} releases, latest {data['info']['version']}"
    if req.specifier:
        detail += f", {len(matching)} match '{req.specifier}'"
    if downloads:
        # pypistats.org 有速率限制（實測連續查詢會回 429），所以失敗時降級成 n/a，不中斷檢查
        try:
            stats = get_json(f"https://pypistats.org/api/packages/{name}/recent")
            detail += f", last_month {stats['data']['last_month']:,}" if stats else ", downloads n/a"
        except urllib.error.HTTPError as e:
            detail += f", downloads n/a (HTTP {e.code})"
        time.sleep(2)
    detail += f' | "{summary[:50]}"'
    return flags, detail


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--min-age-days", type=int, default=90)
    ap.add_argument("--downloads", action="store_true", help="also query pypistats.org (another network call per package)")
    args = ap.parse_args()

    worst = 0
    for path in args.files:
        print(f"== {path.name}")
        for section, line in read_requirements(path):
            try:
                req = Requirement(line)
            except InvalidRequirement as e:
                print(f"  [UNPARSABLE] {line!r}: {e}")
                worst = max(worst, 2)
                continue
            try:
                flags, detail = check(req, args.min_age_days, args.downloads)
            except (urllib.error.URLError, TimeoutError) as e:  # HTTPError 是 URLError 的子類別
                print(f"  {req.name:<22} {section:<14} [ERROR] lookup failed: {e}")
                worst = 3
                continue
            status = "OK" if not flags else " ".join(flags)
            print(f"  {req.name:<22} {section:<14} [{status}] {detail}")
            if HARD & set(flags):
                worst = max(worst, 2)
            elif flags:
                worst = max(worst, 1)
    print({0: "PASS", 1: "WARN (review by a human)", 2: "FAIL", 3: "ERROR (could not verify)"}[worst])
    return worst


if __name__ == "__main__":
    sys.exit(main())
