// Split `total` (an amount in minor currency units, may be negative) among
// people according to non-negative integer weights.

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

ghost predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  // TODO: implement, and add whatever loop invariants and helper lemmas
  // the verifier needs.
}
