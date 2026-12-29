"""檢查品質屬性情境表。它看得到缺格、形容詞與不存在的依據；看不到目標合不合理。
用法：uv run python ch03/lint_scenarios.py 檔案.md [更多檔案]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import doc

FIELDS = ["來源", "刺激", "環境", "對象", "回應", "量測", "怎麼量", "依據"]
VAGUE = ["快速", "即時", "順暢", "穩定", "盡量", "盡快", "合理", "適當", "良好", "友善", "高效", "無感"]
NO_ENV = ["正常情況", "一般情況", "任何時候", "平常"]
UNIT = r"\d[\d.,:]*\s*(%|毫秒|秒|分鐘|小時|人日|次|筆|元|個百分點|以前)"


def known():
    """真的存在的依據編號：需求附件的 E 與訪談的 S0n-An。"""
    text = "".join(p.read_text(encoding="utf-8") for p in [*Path("data/docs").glob("*.md"), *Path("data/interviews").glob("*.md")])
    return set(re.findall(r"^\| (E\d+) \|", text, re.M)) | set(re.findall(r"\*\*(S\d\d-A\d+)\*\*", text))


def check(path):
    r, refs, guesses = doc.Report(Path(path).name), known(), 0
    rows = [row for t in doc.tables(Path(path).read_text(encoding="utf-8")) if "編號" in t[0] and "刺激" in t[0] for row in t]
    for s in rows:
        n = s["編號"]
        for f in FIELDS: r.need(s.get(f, "").strip(), f"{n} 缺「{f}」")
        for f in ("回應", "量測"):
            hit = [w for w in VAGUE if w in s.get(f, "")]; r.need(not hit, f"{n} 的「{f}」用了形容詞：{'、'.join(hit)}")
        if s.get("量測"): r.need(re.search(UNIT, s["量測"]), f"{n} 的「量測」沒有帶單位的數字")
        r.need(s.get("環境", "") not in NO_ENV, f"{n} 的「環境」等於沒寫：{s.get('環境')}")
        cited = re.findall(r"S\d\d-A\d+|\bE\d+", s.get("依據", "")); miss = [c for c in cited if c not in refs]
        r.need(not miss, f"{n} 引用了不存在的依據：{'、'.join(miss)}")
        if s.get("依據"): r.need(cited or "我猜的" in s["依據"], f"{n} 的「依據」沒有編號，也沒有承認是猜的")
        guesses += "我猜的" in s.get("依據", "")
    if rows: print(f"{Path(path).name}：{len(rows)} 條情境，{guesses} 條含有猜的數字")
    return r


if __name__ == "__main__": doc.run(check)
