// 嘗試：同 quota_div，加上 requires Sum(w) > 0
function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

predicate Pre(total: int, w: seq<int>)
{
  |w| > 0 && (forall k :: 0 <= k < |w| ==> w[k] >= 0) && Sum(w) > 0
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
  requires Sum(w) > 0
{
  && |a| == |w|
  && Sum(a) == total
  && (forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1)
  && (forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0)
  && (forall k :: 0 <= k < |w| ==> total * w[k] / Sum(w) <= a[k] <= (total * w[k] + Sum(w) - 1) / Sum(w))
}
