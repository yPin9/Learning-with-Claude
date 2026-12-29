"""兩種帳：一個自助功能要被用幾次、一個共用團隊要服務幾個隊，才打平。標明之外的參數都是假設。"""
from demand import WAITS

WAIT = sum(w["blocked_days"] for w in WAITS) / len(WAITS)
HANDS = .5       # 平台隊每件親手做掉的人日（Ch 22：27 件約 13 人日）
YEARS = 2        # 做一次，用兩年


def worth(loss):
    """每自助一次省下幾個人日。loss＝對方每等一天，實際損失幾分之幾個人日。"""
    return HANDS + loss * WAIT


def uses(build, keep, loss):
    return (build / YEARS + keep) / worth(loss)


def teams(central, alone, left):
    """共用 central 個人；沒有它，每隊自己要花 alone 個人；有了它，每隊仍要花 left 個人。"""
    return central / (alone - left)


if __name__ == "__main__":
    print(f"[一個自助功能] 每件平均等 {WAIT:.1f} 天；全公司 2026 年卡住 {len(WAITS)} 件")
    print("  做的／每年維護（人日）    一年要被用幾次才打平：每等一天損失 0.1 人日   0.25    0.5")
    for name, b, k in (("一個指令　", 15, 5), ("一個小頁面", 40, 15), ("整套入口　", 240, 110)):
        u = [uses(b, k, x) for x in (.1, .25, .5)]
        print(f"  {name} {b:3d}／{k:3d}                                            {u[0]:4.0f}   {u[1]:4.0f}   {u[2]:4.0f}")
    print("[一個共用團隊] 要服務幾個隊才打平（有了它，每隊仍要花 0.2 個人）")
    print("  共用團隊幾個人    沒有它，每隊自己要花 0.5 個人   0.8 個人   1.2 個人   1.7 個人")
    for c in (2, 3, 4, 6):
        print(f"  {c}                                     {teams(c, .5, .2):4.1f}       {teams(c, .8, .2):4.1f}       {teams(c, 1.2, .2):4.1f}       {teams(c, 1.7, .2):4.1f}")
