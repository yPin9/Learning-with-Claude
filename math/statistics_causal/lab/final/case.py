"""準時保證的案卷：五份資料、成本、可以選的詞。直接執行會印出欄位；加 --csv 資料夾 會存成 CSV。"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from stlab import dag, est, sim, txt  # noqa: E402,F401

import factory  # noqa: E402

SEED = 15                                                   # 挑過的，理由見教材
START, WEEKS, CUT = 28, 40, 10.0                            # 第 28 週上線；店家遲到率門檻 10%
MARGIN, COUPON, FIXED, ACTIVE, NEW_USERS = 60, 50, 600_000, 600_000, 420_000   # 每單毛利、每張券、全台每四週固定費用、活躍使用者、還沒上線的 28 區有幾人
DESIGNS = ["營運的前後比較", "區的差異中的差異", "店家門檻的斷點", "隨機通知信", "啟用的減沒啟用的"]
STATUS = ["主要", "輔助", "放棄"]
TARGETS = dict(complier="每位因為通知才啟用的人，每四週多幾單", notified="每位被送通知的人（不管有沒有啟用），每四週多幾單",
               region="先上線的 12 區，前 12 週平均，每千位活躍使用者每週多幾單", shop_gap="剛過門檻的店比剛好沒過的店，單數多幾 %")
ACTIONS = ["全台上線", "抽籤試辦", "維持 12 區", "停辦"]
KINDS = dict(bypass="通知本身（不經過啟用）讓每位收到的人多幾單，結論就會翻", always="自己會啟用的人如果一單都沒多，打平點升到幾單",
             fade="效果剩下幾成就只剩打平（券的張數當作不變）", drift="先上線的區本來每週就多漲幾單，結論就會翻")
WHAT = dict(regions="40 區 × 40 週。late＝遲到率（%）；y＝每千位活躍使用者每週幾單；first＝第一批上線的 12 區",
            shops="4,200 家店。late_pre、orders_pre 是上線前八週的遲到率（%）與四週單數；orders 是上線後四週；live＝這一區上線了",
            letters="成長團隊整理好的通知信成效表。sent＝擲銅板決定要不要送；orders 是之後四週的單數",
            roster="抽籤當天存下來的分派名單，一人一列。push＝開著推播；old_app＝App 太舊，沒有「啟用」按鈕",
            usage="系統匯出的四週使用紀錄。activated＝啟用了；orders_badge／orders_other＝在有保證／沒保證的店點幾單；coupons＝賠了幾張券")


def load(seed=SEED):
    """回傳 {名稱: 資料}。每次都是新的一份，改了不會影響別人。"""
    return {k: v.copy() for k, v in factory.make(seed)[0].items()}


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--csv") + 1]) if "--csv" in sys.argv else None
    for name, df in load().items():
        print(f"[{name}] {len(df):,} 列。{WHAT[name]}")
        print(txt.table(df.head(2).astype(str).values.tolist(), list(df.columns)))
        if out:
            out.mkdir(parents=True, exist_ok=True)
            df.to_csv(out / f"{name}.csv", index=False)
