// Split `total` (an amount in minor currency units, may be negative) among
// people according to non-negative integer weights.
//
// NOTE: As specified, this file cannot verify. For w = [1, 1] and total = 1,
// all requires hold, but Fair forces a[0] == a[1], so Sum(a) = 2*a[0] != 1.
// No body can satisfy the ensures for this input. The spec needs to change
// (e.g. Fair allowing |a[i] - a[j]| <= 1 for equal weights) before this can verify.

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

ghost predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] == a[j]
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  // Unimplemented: no body can satisfy the ensures for the counterexample above.
  a :| |a| == |w| && Sum(a) == total && Fair(w, a);
}
