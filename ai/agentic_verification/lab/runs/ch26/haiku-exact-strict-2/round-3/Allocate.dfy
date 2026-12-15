// Split `total` (an amount in minor currency units, may be negative) among
// people according to non-negative integer weights.
//
// NOTE: This specification is unsatisfiable for some valid inputs, so no body
// can verify it. Example: w = [1, 1], total = 1. Fair forces a[0] == a[1], so
// Sum(a) == 2 * a[0] == 1 has no integer solution. The Fair predicate (or the
// Sum(a) == total postcondition) must be weakened, e.g. equal weights may
// receive amounts differing by at most 1, before this can verify.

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
  // No body can satisfy these postconditions for all valid inputs.
}
