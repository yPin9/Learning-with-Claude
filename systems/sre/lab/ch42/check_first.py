"""先加檢查，還是先自動化？一年 60 場大型開賣，忘記調高台數幾次。"""
from ch27.cost import BAD_ONSALE, MANUAL, ONSALES

AUTO_BREAKS = 0.02                   # 假設：自動化每 50 場壞一次（憑證過期、介面改名、排程沒跑）
CAUGHT = 0.95                        # 假設：開賣前一小時的檢查，20 次抓到 19 次


def missed(rate, check=False):
    return ONSALES * rate * ((1 - CAUGHT) if check else 1)


if __name__ == "__main__":
    print(f"[一年 {ONSALES} 場，開賣時台數不對的有幾場]")
    print("  沒有檢查  有檢查   每年要人動手  做法")
    for name, rate, hands in (("人手動調", MANUAL, 3 * 50 / 60 * 52), ("程式自動調", AUTO_BREAKS, 0)):
        print(f"  {missed(rate):8.2f}  {missed(rate, True):6.2f}   {hands:6.0f} 小時    {name}")
    print(f"  一場的預期損失 {BAD_ONSALE / 10000:.0f} 萬（Ch 3）；光加檢查，一年少掉 {(missed(MANUAL) - missed(MANUAL, True)) * BAD_ONSALE / 10000:.0f} 萬")
