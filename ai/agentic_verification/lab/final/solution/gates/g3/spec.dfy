// 第 3 關的規格鎖（給 lab/ch26/audit.py 用）：Ledger.dfy 裡這些宣告的標頭（predicate 是整段）必須逐字出現。
// 只列「規格」，不列證明：lemma 的本體由 audit.py 之外的檢查負責（gauntlet 另外 grep 它的標頭與 ensures）。
include "../../../../ch26/alloc_quota.dfy"

ghost predicate HalfEven(n: int, d: int, q: int)
  requires d > 0
{
  -d <= 2 * (n - q * d) <= d && ((2 * (n - q * d) == d || 2 * (n - q * d) == -d) ==> q % 2 == 0)
}

method RoundHalfEvenDiv(n: int, d: int) returns (q: int)
  requires d > 0
  ensures HalfEven(n, d, q)
{
}

method Ledger(n: nat, payers: seq<nat>, amts: seq<int>, who: seq<seq<nat>>, weights: seq<seq<int>>) returns (bal: seq<int>)
  requires |payers| == |amts| == |who| == |weights|
  requires forall e :: 0 <= e < |payers| ==> payers[e] < n
  requires forall e :: 0 <= e < |who| ==> |who[e]| == |weights[e]| > 0
  requires forall e, i :: 0 <= e < |who| && 0 <= i < |who[e]| ==> who[e][i] < n
  requires forall e, i :: 0 <= e < |weights| && 0 <= i < |weights[e]| ==> weights[e][i] >= 0
  requires forall e :: 0 <= e < |weights| ==> Sum(weights[e]) > 0
  ensures |bal| == n && Sum(bal) == 0
{
}
