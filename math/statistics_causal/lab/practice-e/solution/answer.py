"""示範解答。設計與決定都不是唯一答案，用處是比較理由。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from case import FEE, MARGIN, SHIP, chapter, data, est, np  # noqa: E402

TARGET = dict(adjust="持卡人", rollout="全部")
SEEN = ["orders_pre", "tenure", "dist", "office"]


def three(e):
    return e.est, e.lo, e.hi


def naive(people):
    return three(est.diff(people.orders[people.card == 0], people.orders[people.card == 1]))


def adjust(people):
    X = np.column_stack([people.card, np.ones(len(people)), people[SEEN]])
    return three(est.ols(people.orders, X).at(0))


def invite(letters):
    return three(est.iv(letters.orders, letters.card, letters.invited)[0])


def points(gift):
    return three(est.rdd(gift.orders, gift.points, 300, 80))


def per_holder(panel, people, how):
    """每千人每週多幾單 → 每位活躍使用者每四週（×4÷1000）→ 每位持卡人每四週（÷持卡率）。"""
    c = chapter(32)
    Y = panel.y.to_numpy().reshape(40, -1)                            # 一列一區、一欄一週
    who = np.array([c.KEYS.index(k) for k in panel.cohort[panel.week == 1]])
    e, se = c.estimate(Y, who, c.weights(how))                        # 標準誤以區為單位
    unit = 4 / 1000 / people.card.mean()
    return e * unit, (e - 1.96 * se) * unit, (e + 1.96 * se) * unit


def rollout(panel, people):
    return per_holder(panel, people, chapter(32).cs)                  # 每個上線中的區週一票


def late(panel, people):
    c = chapter(32)
    return per_holder(panel, people, lambda M: c.att(M, 2)[..., c.ON[2]].mean(-1))


def with_card():
    """四群人有卡時各點幾單。前兩個直接平均，後兩個要用推算的。"""
    people, letters, gift, panel = (data(k)[0] for k in ("people", "letters", "gift", "panel"))
    hold = people[people.card == 1]
    third = hold[hold.region.isin(panel.region[panel.start == 40])]
    y, d, z = (letters[c].to_numpy(float) for c in ("orders", "card", "invited"))
    x = gift.points - 300
    m = (x >= 0) & (x < 80)
    return (hold.orders.mean(), third.orders.mean(), chapter(34).movers(y, d, z).est,        # Ch 34：只看信造成的差
            chapter(33).edge(gift.orders[m].to_numpy(), x[m].to_numpy(), 1 - x[m].to_numpy() / 80))   # Ch 33：右線的端點


HOLD, THIRD, COMPLY, EDGE = with_card()


def even(orders, fee=FEE):
    return (SHIP * orders - fee) / MARGIN


TABLE = dict(
    naive=dict(who="兩群不同的人", orders=HOLD, fee=129, breakeven=even(HOLD), fails="甲",
               assume="持卡和沒持卡的人，就算都沒有卡也會點一樣多"),
    adjust=dict(who="持卡人", orders=HOLD, fee=129, breakeven=even(HOLD), fails="甲",
                assume="前期單數、年資、距離、地址都一樣的兩個人，誰辦卡和之後點多少無關"),
    invite=dict(who="收到信才辦的人", orders=COMPLY, fee=129, breakeven=even(COMPLY), fails="乙",
                assume="信只透過「讓人辦卡」這一條路影響單數，也沒有人因為收到信反而不辦"),
    points=dict(who="剛滿門檻的人", orders=EDGE, fee=0, breakeven=even(EDGE, 0), fails="丙",
                assume="299 點和 300 點的人，除了送卡以外沒有別的差別，也沒有人挑得準自己落在哪一邊"),
    rollout=dict(who="持卡人", orders=HOLD, fee=129, breakeven=even(HOLD), fails="戊",
                 assume="沒開辦的話各區會一起漲跌；開辦只透過持卡的人影響單數；當時的持卡率和現在差不多"),
    late=dict(who="第三批的持卡人", orders=THIRD, fee=129, breakeven=even(THIRD), fails="戊",
              assume="和上一列相同，而且只看 8 個區，要相信這 8 區沒有自己的特殊事件"),
)
FLIPS = dict(adjust=0.026, invite=0.055, rollout=0.070)

CHOICES = dict(
    加碼=dict(design="rollout", effect=0.72, verdict="不做", why="像現在持卡人的人，每位每四週多 0.72 單，離打平的 1.27 還很遠"),
    寄信=dict(design="invite", effect=0.63, verdict="先試", payback=12.3, why="這群人賺錢，但首月優惠要 12 期以上才回本，退訂沒算進去",
              test="新的一批人隨機分三組：不寄、寄首月 NT$1、寄首月 NT$65；看 12 週的辦卡率、每封信每四週賺多少、退訂率，三個合起來算，回本不超過 10 期才擴大"),
    門檻=dict(design="points", effect=1.07, verdict="不做", why="送的卡沒有月費，要多 3.7 單才打平，量到的只有三成"),
    新區=dict(design="late", effect=0.20, verdict="不做", why="有沒有效果還不知道，但就算取上緣 0.46 也遠低於打平點"),
    上限=dict(design=None, effect=None, verdict="先試", why="五個設計都沒有改過這條規則，猜不出點很兇的人會少點還是退卡",
              test="隨機挑一成持卡人改成最多 5 單，看 12 週的每人利潤與退訂率；利潤區間整段大於 0、退訂率上緣沒有多 2 個百分點才全面改"),
)
ONE_NUMBER = None
ONE_REPLY = "五個數字來自好幾群不同的人，有的還混著選擇偏誤，平均之後不屬於任何一群人。能給的是每個決定各一個數字"
NUMBERS = {"五列直接平均，寫出來是為了說明為什麼不用": 1.33}
