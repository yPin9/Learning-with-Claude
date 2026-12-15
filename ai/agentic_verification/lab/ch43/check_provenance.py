"""檢查一份 in-toto Statement v1 + SLSA provenance v1：先驗結構，再驗政策。

用法：python check_provenance.py <statement.json> <artifact> <expected-git-commit>
結構（spec 規定的欄位）：S1–S4；政策（我們自己決定信任什麼）：P1–P4；隱私：X1。
注意：這支只看 JSON 內容，不驗簽章——簽章由 cosign verify-blob-attestation 驗。
沒簽章的 provenance 誰都能寫，這支腳本通過不代表它是真的。
"""

import hashlib
import json
import re
import sys

TRUSTED_BUILDERS = {"https://example.com/builders/release-ci@v1"}
KNOWN_BUILD_TYPES = {"https://example.com/buildtypes/git-archive/v1"}
EXPECTED_EXTERNAL = {"repository": "https://example.com/team/tabsplit", "ref": "refs/heads/main"}
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)
HOME = re.compile(r"(/Users/|/home/|[A-Za-z]:\\Users\\)")


def strings(x, path="$"):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from strings(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from strings(v, f"{path}[{i}]")
    elif isinstance(x, str):
        yield path, x


def check(st: dict, artifact: str, commit: str) -> list[str]:
    errs = []
    # S1：in-toto Statement v1 的外框
    if st.get("_type") != "https://in-toto.io/Statement/v1":
        errs.append(f"S1 _type 不是 in-toto Statement v1: {st.get('_type')!r}")
    subjects = st.get("subject") or []
    if not subjects or not all(s.get("digest") for s in subjects):
        errs.append("S2 subject 為空，或有 subject 沒有 digest")
    if st.get("predicateType") != "https://slsa.dev/provenance/v1":
        errs.append(f"S3 predicateType 不是 SLSA provenance v1: {st.get('predicateType')!r}")
    pred = st.get("predicate", {})
    bd, rd = pred.get("buildDefinition", {}), pred.get("runDetails", {})
    for name, val in [("buildDefinition.buildType", bd.get("buildType")),
                      ("buildDefinition.externalParameters", bd.get("externalParameters")),
                      ("runDetails.builder.id", rd.get("builder", {}).get("id"))]:
        if val is None:
            errs.append(f"S4 缺必要欄位 {name}")
    # P1：subject 的雜湊要等於手上這個檔案
    digest = hashlib.sha256(open(artifact, "rb").read()).hexdigest()
    if digest not in {s.get("digest", {}).get("sha256") for s in subjects}:
        errs.append(f"P1 檔案 sha256 {digest[:12]}… 不在 subject 裡")
    # P2：只信任我們認得的 builder 與 buildType
    if rd.get("builder", {}).get("id") not in TRUSTED_BUILDERS:
        errs.append(f"P2 不信任的 builder.id: {rd.get('builder', {}).get('id')!r}")
    if bd.get("buildType") not in KNOWN_BUILD_TYPES:
        errs.append(f"P2 不認得的 buildType: {bd.get('buildType')!r}")
    # P3：externalParameters 必須完全等於預期（多一個沒見過的參數也算失敗）
    ext = bd.get("externalParameters") or {}
    for k in sorted(set(ext) | set(EXPECTED_EXTERNAL)):
        if ext.get(k) != EXPECTED_EXTERNAL.get(k):
            errs.append(f"P3 externalParameters.{k} = {ext.get(k)!r}，預期 {EXPECTED_EXTERNAL.get(k)!r}")
    # P4：建置來源 commit 必須是我們審過、驗過的那一個
    commits = {d.get("digest", {}).get("gitCommit") for d in bd.get("resolvedDependencies", [])}
    if commit not in commits:
        errs.append(f"P4 resolvedDependencies 沒有預期的 commit {commit[:7]}")
    # X1：provenance 常會公開，不能夾帶 session UUID 或家目錄路徑
    for path, s in strings(st):
        if UUID.search(s) or HOME.search(s):
            errs.append(f"X1 {path} 疑似洩漏識別資訊")
    return errs


def main() -> int:
    st = json.load(open(sys.argv[1], encoding="utf-8"))
    errs = check(st, sys.argv[2], sys.argv[3])
    print("PASS" if not errs else "FAIL")
    for e in errs:
        print("  " + e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
