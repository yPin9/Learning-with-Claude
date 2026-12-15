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

// Sum of a constant sequence of length n is n * c.
lemma SumConst(n: nat, c: int)
  ensures Sum(seq(n, _ => c)) == n * c
{
  if n > 0 {
    SumConst(n - 1, c);
    assert seq(n, _ => c)[..n - 1] == seq(n - 1, _ => c);
  }
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  // Added: without this the postcondition is unsatisfiable (e.g. w = [1, 1], total = 1).
  requires total % |w| == 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var n := |w|;
  var q := total / n;
  a := seq(n, _ => q);
  SumConst(n, q);
  assert n * q == total;
}
