include "Spec.dfy"

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert |s + [x]| == |s| + 1;
  assert (s + [x])[|s + [x]| - 1] == x;
  assert (s + [x])[..|s + [x]| - 1] == s;
  assert Sum(s + [x]) == Sum((s + [x])[..|s + [x]| - 1]) + (s + [x])[|s + [x]| - 1];
}

lemma ZeroFromBounds(s: int, x: int)
  requires s > 0
  requires -s < s * x < s
  ensures x == 0
{
  if x >= 1 {
    assert s * (x - 1) >= 0;
    assert s * x == s * (x - 1) + s;
    assert s * x >= s;
  } else if x <= -1 {
    assert s * (x + 1) <= 0;
    assert s * x == s * (x + 1) - s;
    assert s * x <= -s;
  }
}

lemma MulStrictInv(s: int, x: int, y: int)
  requires s > 0
  requires s * x < s * y
  ensures x < y
{
  if x >= y {
    assert s * (x - y) >= 0;
    assert s * x - s * y == s * (x - y);
  }
}

lemma FairFromQuota(s: int, t: int, w: seq<int>, a: seq<int>, i: int, j: int)
  requires s > 0
  requires |a| == |w|
  requires 0 <= i < |w| && 0 <= j < |w|
  requires w[i] == w[j]
  requires s * a[i] - s < t * w[i] < s * a[i] + s
  requires s * a[j] - s < t * w[j] < s * a[j] + s
  ensures a[i] - a[j] <= 1
{
  assert t * w[i] == t * w[j];
  assert s * (a[j] + 2) == s * a[j] + 2 * s;
  assert s * a[i] < s * (a[j] + 2);
  MulStrictInv(s, a[i], a[j] + 2);
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  var S := Sum(w);
  assert S > 0;
  var D := 0;
  a := [];
  var i := 0;

  while i < |w|
    invariant 0 <= i <= |w|
    invariant S == Sum(w) && S > 0
    invariant |a| == i
    invariant 0 <= D < S
    invariant D == total * Sum(w[..i]) - S * Sum(a)
    invariant forall k :: 0 <= k < i ==> S * a[k] - S < total * w[k] < S * a[k] + S
  {
    var X := D + total * w[i];
    var ai := X / S;
    var Dn := X % S;
    assert X == S * ai + Dn;
    assert 0 <= Dn < S;
    assert S * ai - S < total * w[i] < S * ai + S;

    SumAppend(a, ai);
    SumAppend(w[..i], w[i]);
    assert w[..i + 1] == w[..i] + [w[i]];
    assert total * Sum(w[..i + 1]) == total * Sum(w[..i]) + total * w[i];
    assert S * Sum(a + [ai]) == S * Sum(a) + S * ai;

    a := a + [ai];
    D := Dn;
    i := i + 1;
  }

  assert i == |w|;
  assert w[..|w|] == w;
  assert Sum(w[..|w|]) == S;
  assert total * Sum(w[..|w|]) == total * S;
  assert S * (total - Sum(a)) == total * S - S * Sum(a);
  ZeroFromBounds(S, total - Sum(a));
  assert Sum(a) == total;

  forall i1, j1 | 0 <= i1 < |w| && 0 <= j1 < |w| && w[i1] == w[j1]
    ensures a[i1] - a[j1] <= 1
  {
    FairFromQuota(S, total, w, a, i1, j1);
  }

  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == total * 0;
    assert total * 0 == 0;
    ZeroFromBounds(S, a[k]);
  }
}
