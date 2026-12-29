"""檢查定位稿：五塊齊不齊、每個主張有沒有出處、引文對不對、說話的人是不是那個客群、獨有能力是不是真的獨有。
用法：python ch07/check_positioning.py 單店=ch07/drafts/single.csv [客群=檔案 ...]   有一份不通過就 exit 1"""
import csv, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data

HERE = Path(__file__).parent
PARTS = ["替代方案", "獨有能力", "價值", "最在意的客戶", "市場類別"]
WHO = dict(V01="單店", V02="單店", V03="連鎖", V04="連鎖", V05="診所", V06="診所", V07="多店", V08="連鎖", V09="日本", V10="夥伴")
VOICE, v = {}, ""
for line in (data.DATA / "voices.md").read_text(encoding="utf-8").splitlines():
    if m := re.match(r"## (V\d+)", line): v = m[1]
    elif m := re.match(r"\s+- (A\d+)：(.+)", line): VOICE[f"{v}-{m[1]}"] = m[2]
CAN = {(r["id"], r["alternative"]): r["can"] for r in csv.DictReader(open(HERE / "capabilities.csv", encoding="utf-8"))}
ALTS = {a for _, a in CAN} - {"晴班"}


def cite(seg, r):
    """回傳這一列的出處問題；沒有問題回空字串。"""
    src, q = r["source"].strip(), r["quote"].strip()
    if not src: return "沒有出處"
    if src == "pmf_survey":                                       # 問卷出處：重算「會回去用試算表或群組」的份數
        p = data.load("pmf_survey"); p = p[p.segment == seg]
        real = f"{p.would_use_instead.isin(['試算表', 'LINE 群組']).sum()}/{len(p)}"
        return "" if q == real else f"問卷重算是 {real}，稿子寫 {q}"
    if src not in VOICE: return f"出處 {src} 不存在"
    if not q or q not in VOICE[src]: return f"「{q}」不在 {src} 的原話裡"
    return ""


def check(seg, path):
    rows = list(csv.DictReader(open(path, encoding="utf-8"))); bad, todo = [], []
    get = lambda p: [r for r in rows if r["part"] == p and r["text"].strip()]
    bad += [f"缺「{p}」" for p in PARTS if not get(p)]
    if not get("反對"): bad.append("沒有任何反對的證據：是沒有，還是沒有找？")
    for r in rows:
        if r["part"] != "市場類別" and (e := cite(seg, r)): bad.append(f"{r['part']}：{e}")
    alts = [r["text"] for r in get("替代方案")]
    bad += [f"替代方案「{a}」不是客戶會改用的東西" for a in alts if a not in ALTS]
    for r in get("獨有能力"):
        if (r["cap"], "晴班") not in CAN: bad.append("獨有能力沒有對到能力表，無法和替代方案比"); continue
        if CAN[r["cap"], "晴班"] != "做得到": bad.append(f"{r['cap']} 我們自己做不到")
        for a in alts:
            if (got := CAN.get((r["cap"], a))) == "做得到": bad.append(f"{r['cap']}：{a} 也做得到，不是獨有")
            elif got == "不知道": todo.append(f"{r['cap']}：沒有問過{a}做不做得到，先不能說獨有")
    for r in get("最在意的客戶"):
        if (w := WHO.get(r["source"][:3])) and w != seg: bad.append(f"最在意的客戶：說話的人是{w}，不是{seg}")
    print(f"[{seg}] {Path(path).name}：" + (f"不通過，{len(bad)} 個問題" if bad else f"通過，{len(todo)} 件待查"))
    for x in bad: print(f"  ✗ {x}")
    for x in todo: print(f"  ？ {x}")
    return not bad


jobs = [a.split("=", 1) for a in sys.argv[1:]]
if not jobs or any(len(j) != 2 for j in jobs): sys.exit(__doc__)
if not all([check(s, p) for s, p in jobs]): sys.exit(1)
