// Split `total` (an amount in minor currency units, may be negative) among
// people according to non-negative integer weights.

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

ghost predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] == a[j]
}

// NOTE: This specification is unsatisfiable for some inputs, so no body can
// verify it. Counterexample: total = 1, w = [1, 1].
//   Sum(a) == 1 and a[0] == a[1] force 2*a[0] == 1, which has no integer solution.
// More generally, it fails whenever the weight classes cannot absorb `total`
// exactly in equal shares (e.g. all weights equal to n >= 2 and total % n != 0).

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  // Unimplemented: no body can satisfy the ensures clauses for all inputs.
}
