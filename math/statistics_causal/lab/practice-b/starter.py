"""複製成 mine.py 再填。單位一律是「每人、14 天」；比例用小數（0.4 個百分點寫 0.004）。"""
from factory import est, np  # noqa: F401

DESIGN = dict(
    對誰="", 改動="", 結果="", 多久="", 摘要="",  # Ch 1 的五項
    unit="",             # 用什麼分派："user"、"checkout"、"region"
    primary="",          # 主指標："orders"、"spend"、"success"（結帳成功率）、"orders_per_buyer"
    breakeven=None,      # 打平點：每人 14 天要多幾單
    worth=None,          # 真正的效果是多少的時候，沒上線會懊惱
    level=0.95, power=0.80,
    need=dict(orders=None, ticket=None, spend=None),  # 三個指標各自要每組幾人
    n=None,              # 第一次看結果時，每組幾人
    enroll_days=None,    # 開放進場幾天
    total_days=None,     # 從第一人進場到可以看結果，共幾天
    extend=None,         # 判「延長」時每組再加幾人；不延長填 0
    explore=[],          # 只看、不拿來決定的指標或分群
    promise=dict(值得時上線=None, 打平時上線=None, 護欄破時上線=None, 第一次就得延長=None),  # 開跑前先算出來的機率
)


def analyse(df):
    """df 一人一列。回傳 srm（p 值）與三個指標的 (估計, 下緣, 上緣)，都是新版 − 舊版。"""
    return dict(srm=None, orders=None, ticket=None, spend=None)


def decide(r, stage):
    """r 是 analyse 的回傳值，stage 是第幾次看（1 或 2）。回傳 "上線"、"不上線"、"延長"、"查資料" 其中之一。"""


VERDICTS = dict(甲="", 乙="", 丙="")  # 先用眼睛判，再跑檢查器
