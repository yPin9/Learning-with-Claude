"""同一個人的加班紀錄，用台灣和日本的條文各檢查一次。教學用的簡化，不是法遵工具，也不是法律意見。
台灣：勞動基準法第 32 條第 2 項。日本：労働基準法第 36 條第 3～6 項（原則 45／360；特別條款 720、一年最多 6 個月超過 45；含休日 單月未滿 100、2～6 個月平均 80 以內）。沒有做：變形工時、研發等例外、休息日與例假的分類。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table


def taiwan(ot, agreed=False):
    """agreed＝工會或勞資會議同意提高到 54／三個月 138。"""
    cap = 54 if agreed else 46; out = [f"第 {i + 1} 個月 {x} 小時，超過 {cap}" for i, x in enumerate(ot) if x > cap]
    if agreed: out += [f"第 {i + 1}–{i + 3} 個月合計 {sum(ot[i:i + 3])}，超過 138" for i in range(len(ot) - 2) if sum(ot[i:i + 3]) > 138]
    return out


def japan(ot, holiday, special=False):
    """ot＝法定時間外、holiday＝法定休日工作，都是每月小時。special＝協定裡有特別條款。"""
    if len(ot) != len(holiday): raise ValueError("加班與休日的月數不一樣")
    out = []; both = [a + b for a, b in zip(ot, holiday)]; over = [i + 1 for i, x in enumerate(ot) if x > 45]
    if not special: out += [f"第 {i} 個月 {ot[i - 1]} 小時，超過 45，協定沒有特別條款" for i in over]
    elif len(over) > 6: out.append(f"一年有 {len(over)} 個月超過 45，最多 6 個月")
    if sum(ot) > (720 if special else 360): out.append(f"累計 {sum(ot)}，超過 {720 if special else 360}")
    out += [f"第 {i + 1} 個月含休日 {x} 小時，沒有低於 100" for i, x in enumerate(both) if x >= 100]
    for k in range(2, 7):
        for i in range(len(both) - k + 1):
            if sum(both[i:i + k]) / k > 80: out.append(f"第 {i + 1}–{i + k} 個月平均 {sum(both[i:i + k]) / k:.1f}，超過 80")
    return out


if __name__ == "__main__":
    CASES = [("甲：每月都差不多", [44, 46, 44, 44, 44, 44], [0] * 6, False, False), ("乙：每月 45，連續九個月", [45] * 9, [0] * 9, False, False), ("丙：年底很忙，協定有特別條款", [40, 70, 68, 40, 40, 40], [0, 16, 14, 0, 0, 0], True, True)]
    for name, ot, hol, ag, sp in CASES:
        print(f"[{name}] 加班 {ot}" + (f"、休日 {hol}" if any(hol) else "")); print("  台灣：" + ("；".join(taiwan(ot, ag)) or "沒有提醒")); print("  日本：" + ("；".join(japan(ot, hol, sp)) or "沒有提醒"))
    if taiwan([46]) or not taiwan([47]) or japan([45], [0]) or not japan([46], [0]) or not japan([80], [20], True) or japan([80, 80], [0, 0], True) or not japan([81, 80], [0, 0], True): sys.exit("邊界值判錯了")
    print("[邊界值] 台灣 46 過、47 提醒；日本 45 過、46 提醒，含休日 100 提醒，兩個月平均 80 過、80.5 提醒：都對")
    table([["上限寫在哪裡", "法律", "法律，加上每個據點自己的協定"], ["誰同意", "工會或勞資會議", "過半數工會或過半數代表，書面，要申報"], ["要看幾個月", "1 個月；提高後加看 3 個月", "1 個月、2～6 個月平均、1 年"], ["休假日上班", "休息日算進加班，例假與國定假日另外管", "法定休日另外記，單月與平均要合起來算"]], ["", "台灣", "日本"])
