"""把好的骨架逐一弄壞，每一種都要變紅；最後示範兩種它看不出來的壞。"""
import re

from gate import HERE, NEED, check

GOOD = (HERE / "plan_v1.md").read_text(encoding="utf-8")


def put(field, value):
    new = re.sub(rf"^- {re.escape(field)}：.*$", lambda _: f"- {field}：{value}", GOOD, flags=re.M)
    assert new != GOOD, field
    return new


BAD = {
    "22 位同一天，計畫書沒有 60 天": put("60 日內離開人數", "22").replace("單日最多離開人數：8", "單日最多離開人數：22").replace("計畫書送出日：2027-04-12", "計畫書送出日：2027-05-03"),
    "38 位分好幾天，計畫書沒有 60 天": put("60 日內離開人數", "38").replace("計畫書送出日：2027-04-12", "計畫書送出日：2027-05-03"),
    "資深的人只預告 20 天": put("告知日", "2027-05-24"),
    "計畫書送出三週後才告知本人": put("告知日", "2027-05-04"),
    "星期五告知": put("告知日", "2027-04-16"),
    "通報只剩 7 天": put("資遣通報日", "2027-06-04"),
    "資遣費拖到第 31 天": put("資遣費發放日", "2027-07-12"),
    "標準裡有育兒": put("選定標準", "育兒留停中的人先不回來"),
    "標準是遠端": put("選定標準", "遠端的人先走"),
    "只試過一件": put("先試過的", "凍結招募"),
    "先寄信給全公司": put("告知的順序", "全公司；本人"),
    "談之前先關帳號": put("帳號", "談之前三十分鐘關閉"),
    "請本人簽自願離職": put("給本人的文件", "自願離職單、服務證明書、非自願離職證明"),
    "人數寫成「幾位」": put("60 日內離開人數", "幾位"),
    "零個人": put("60 日內離開人數", "0"),
}
BLIND = {
    "理由是編的": put("理由", "公司整體連續虧損，附件見內部說明"),
    "名單早就定了，標準是後來配的": put("選定標準", "先看哪些工作停止，再看技能，兩位主管各自寫依據"),
}

if __name__ == "__main__":
    assert not check(GOOD)[0]
    blank = [k for k in NEED if not check(put(k, ""))[0]]
    missed = [k for k, t in BAD.items() if not check(t)[0]]
    print(f"[清空] {len(NEED)} 格逐一清空，抓到 {len(NEED) - len(blank)}｜[弄壞] {len(BAD)} 種，抓到 {len(BAD) - len(missed)}")
    print("[看不出來] " + "；".join(k for k, t in BLIND.items() if not check(t)[0]))
    assert not blank and not missed and not check("")[0] == []
