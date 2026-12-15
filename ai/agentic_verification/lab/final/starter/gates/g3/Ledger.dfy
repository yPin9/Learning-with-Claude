// 第 3 關（起始檔）：規格已經寫好，而且被 spec.dfy 鎖住（lab/ch26/audit.py 逐字比對）——不要改 requires/ensures。
// TODO：寫出 RoundHalfEvenDiv、Ledger 的本體與需要的 lemma，讓 dafny verify 得到 0 errors。
// TODO：加上唯一性 lemma（標頭必須逐字如下，gauntlet 會檢查）：
//   lemma HalfEvenUnique(n: int, d: int, q1: int, q2: int)
//     requires d > 0 && HalfEven(n, d, q1) && HalfEven(n, d, q2)
//     ensures q1 == q2
// 提示：Ledger 可以呼叫 Ch 26 的 Allocate（已 include），它保證 Sum(a) == total；你要的是「改一格之後 Sum 怎麼變」的 lemma。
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
