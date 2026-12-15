// 基準規格 4：再加 quota 條款，Ch 26 的 alloc_quota.dfy。quota 變體在這份規格下必須驗證通過。
function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

predicate Pre(total: int, w: seq<int>)
{
  |w| > 0 && (forall k :: 0 <= k < |w| ==> w[k] >= 0) && Sum(w) > 0
}

predicate Post(total: int, w: seq<int>, a: seq<int>)
{
  && |a| == |w|
  && Sum(a) == total
  && (forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1)
  && (forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0)
  && (forall k :: 0 <= k < |w| ==> Sum(w) * a[k] - Sum(w) < total * w[k] < Sum(w) * a[k] + Sum(w))
}
