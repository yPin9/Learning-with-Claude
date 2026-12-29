"""誰會壞、壞了值多少、要改幾份程式。資料：api_usage.csv 接 tenants.csv。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

T = {r["tenant_id"]: r for r in costs.read("tenants.csv")}
V1 = [a | T[a["tenant_id"]] for a in costs.read("api_usage.csv") if a["version"] == "v1"]
PARSE = [a for a in V1 if a["parses_status_text"] == "1"]
LOST = [a for a in PARSE if a["reachable_contact"] == "0"]
V2_DAY = "2024-01-01"                                            # D10：v2 在 2024-01 上線


def fee(rows): return sum(int(a["monthly_fee"]) for a in rows)


def main():
    line = lambda name, L: (name, len(L), f"{fee(L):,}", f"{fee(L) / case.REVENUE_PER_MONTH:.0%}")
    print("[改一個字，誰會有感]")
    table([line("用 v1", V1), line("其中解析狀態文字", PARSE), line("其中又聯絡不到人", LOST)], ["", "家數", "月費合計", "占營收"], right=(1, 2, 3))
    late = [a for a in V1 if a["since"] >= V2_DAY]
    print(f"[v2 上線之後才簽約，用的卻是 v1] {len(late)} 家，占 v1 的 {len(late) / len(V1):.0%}；最晚一家 {max(a['since'] for a in late)}")
    print("[259 家其實是幾份程式]"); rows = []
    for c, how in (("php-sdk/1.2", "我們的 SDK，改一次，各店要升級"), ("php-sdk/1.4", "同上"), ("ERP 外掛", "一家廠商，改一次"), ("自寫", "一家一份")):
        L = [a for a in PARSE if a["client"] == c]; rows.append((c, len(L), sum(a["reachable_contact"] == "0" for a in L), f"{fee(L):,}", how))
    table(rows, ["客戶端", "解析文字", "聯絡不到", "月費合計", "改法"], right=(1, 2, 3))
    keep, one = 16 * case.PERSON_DAY, fee(LOST) / len(LOST) * 12
    print(f"[停掉 v1 值不值得] 假設維護 v1 一季 4 人日：一年省 {keep:,} 元；聯絡不到的店平均一家一年付 {one:,.0f} 元")


if __name__ == "__main__": main()
