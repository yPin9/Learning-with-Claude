"""裁減計畫的關卡：缺什麼、日期對不對、有沒有碰到不能用的標準。

它抓得到漏寫與算錯，抓不到理由是不是真的。通過不等於合法；不是法律意見。
條文查證日 2026-12-29：勞基法 16、19；勞退條例 12；就服法 33；大量解僱勞工保護法 2、4、13。
用法：gate.py 計畫.md [...]
"""
import re

from base38 import *
from ellab.docs import fields

NEED = ["理由", "先試過的", "停掉的工作", "選定標準", "沒選的標準", "在職勞工人數", "60 日內離開人數", "單日最多離開人數", "計畫書送出日", "告知日", "最後工作日",
        "資遣通報日", "資遣費發放日", "最長年資", "告知的順序", "帳號", "給本人的文件", "有職缺時先問誰", "留下來的人", "誰承擔後果"]
NEVER = ["年齡", "年紀", "性別", "懷孕", "育兒", "請假", "病假", "工會", "身心障礙", "申訴"]        # 法律明列，或直接指向法律保護的人
PROXY = ["遠端", "考績最後", "等第最低", "配合度", "態度", "月薪最高", "薪水最高"]                # 看似中性，挑出來的會是某一群人


def num(s):
    if not re.fullmatch(r"\d+(\.\d+)?", s or ""):
        raise ValueError(s)
    return float(s)


def check(text):
    """回傳 (一定要改的, 提醒)。"""
    f = fields(text)
    bad, note = [f"沒有寫「{k}」" for k in NEED if not f.get(k)], []
    def get(k, cast):
        try:
            return cast(f[k])
        except (KeyError, ValueError):
            if f.get(k):
                bad.append(f"「{k}」看不懂：{f[k]}")
    n, cut, single = (get(k, num) for k in NEED[5:8])
    plan, tell, last, report, pay = (get(k, date.fromisoformat) for k in NEED[8:13])
    years = get("最長年資", num)
    if None not in (n, cut, single):
        if not 0 < single <= cut <= n:
            bad.append("人數兜不起來：單日 ≤ 60 日內 ≤ 在職，而且要大於 0")
        elif is_mass_layoff(n, cut, single):
            if plan and last and (last - plan).days < 60:
                bad.append(f"達到大量解僱：計畫書要在 {last - timedelta(60)} 以前送出，現在寫 {plan}")
        elif cut >= n * .05:
            note.append("沒有到大量解僱門檻；渡口自訂 5% 以上一樣照 60 天、書面標準、先協商來做")
            if plan and last and (last - plan).days < 60:
                bad.append(f"沒有做到自訂的 60 天：最後工作日最早是 {plan + timedelta(60)}")
    if tell and last and years is not None and (last - tell).days < notice_days(years):
        bad.append(f"年資 {years:g} 年要預告 {notice_days(years)} 天，現在只有 {(last - tell).days} 天")
    if tell and plan and (tell - plan).days > 1:
        bad.append(f"計畫書送出後，受影響的人晚 {(tell - plan).days} 天才知道")
    if tell and tell.weekday() >= 4:
        bad.append(f"告知日 {tell} 是星期{'一二三四五六日'[tell.weekday()]}：接下來兩天找不到人問")
    if report and last and (last - report).days < 10:
        bad.append(f"資遣通報最晚 {last - timedelta(10)}，現在寫 {report}")
    if pay and last and not 0 <= (pay - last).days <= 30:
        bad.append(f"資遣費要在 {last} 到 {last + timedelta(30)} 之間發給，現在寫 {pay}")
    rule = f.get("選定標準", "")
    if hit := [w for w in NEVER if w in rule]:
        bad.append(f"選定標準碰到法律保護的事由：{'、'.join(hit)}")
    if hit := [w for w in PROXY if w in rule]:
        bad.append(f"選定標準會挑出特定的一群人：{'、'.join(hit)}")
    if f.get("先試過的") and len(re.split("[；;]", f["先試過的"])) < 3:
        bad.append("先試過的不到三件；法院與同事都會問")
    order = [x.strip() for x in re.split("[；;]", f.get("告知的順序", ""))]
    if order != [""] and "全公司" in " ".join(order) and not any("本人" in x for x in order[:next(i for i, x in enumerate(order) if "全公司" in x)]):
        bad.append("本人比全公司晚知道")
    if re.search(r"(告知|談)(之)?前", f.get("帳號", "")):
        bad.append("帳號在談之前就關：本人會從登入失敗知道這件事")
    papers = f.get("給本人的文件", "")
    if "自願離職" in papers.replace("非自願離職", ""):
        bad.append("不可以請本人簽自願離職")
    for w in ("非自願離職證明", "服務證明"):
        if papers and w not in papers:
            bad.append(f"給本人的文件少了：{w}")
    if f.get("誰承擔後果") in ("公司", "大家", "管理層"):
        bad.append("誰承擔後果要寫到人")
    return bad, note


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：gate.py 計畫.md [...]"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad, note = check(Path(a).read_text(encoding="utf-8"))
        fail += bool(bad)
        print(("✗ " if bad else "✓ ") + Path(a).name + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
        for b in note:
            print("   提醒：", b, sep="")
    sys.exit(bool(fail))
