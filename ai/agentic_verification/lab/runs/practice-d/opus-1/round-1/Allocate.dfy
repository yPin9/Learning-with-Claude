include "Spec.dfy"

lemma QuotaStep(S: int, X: int, d: int)
  requires S > 0
  ensures S*((X+d)/S - X/S) - S < d < S*((X+d)/S - X/S) + S
{
  var q1 := X / S;
  var r1 := X % S;
  var q2 := (X + d) / S;
  var r2 := (X + d) % S;
  assert X == S*q1 + r1;
  assert X + d == S*q2 + r2;
  assert 0 <= r1 < S && 0 <= r2 < S;
  assert S*(q2 - q1) == S*q2 - S*q1;
  assert d == S*(q2 - q1) + r2 - r1;
}

lemma DivMul(t: int, S: int)
  requires S > 0
  ensures (t*S)/S == t
{
  var q := (t*S)/S;
  var r := (t*S)%S;
  assert t*S == S*q + r && 0 <= r < S;
  var d := t - q;
  assert S*d == S*t - S*q;
  assert S*d == r;
  if d >= 1 {
    assert S*d == S*(d-1) + S;
    assert S*(d-1) >= 0;
  }
  if d <= -1 {
    assert S*d == S*(d+1) - S;
    assert S*(-(d+1)) >= 0;
    assert S*(d+1) == -(S*(-(d+1)));
  }
}

lemma FairPair(S: int, ai: int, aj: int, x: int)
  requires S > 0
  requires S*ai - S < x < S*aj + S
  ensures ai - aj <= 1
{
  if ai - aj >= 2 {
    var d := ai - aj;
    assert S*ai == S*aj + S*d;
    assert S*(d-2) >= 0;
    assert S*d == S*(d-2) + 2*S;
  }
}

lemma ZeroLemma(S: int, a: int)
  requires S > 0
  requires S*a - S < 0 < S*a + S
  ensures a == 0
{
  if a >= 1 {
    assert S*a == S*(a-1) + S;
    assert S*(a-1) >= 0;
  }
  if a <= -1 {
    assert S*a == S*(a+1) - S;
    assert S*(-(a+1)) >= 0;
    assert S*(a+1) == -(S*(-(a+1)));
  }
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  var S := Sum(w);
  a := [];
  var p := 0;
  var prev := 0;
  var i := 0;
  assert w[..0] == [];
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant p == Sum(w[..i])
    invariant prev == (total * p) / S
    invariant Sum(a) == prev
    invariant forall k :: 0 <= k < i ==> S*a[k] - S < total*w[k] < S*a[k] + S
  {
    var np := p + w[i];
    var next := (total * np) / S;
    QuotaStep(S, total*p, total*w[i]);
    assert total*np == total*p + total*w[i];
    var olda := a;
    a := a + [next - prev];
    assert a[..|a|-1] == olda;
    assert a[|a|-1] == next - prev;
    assert Sum(a) == Sum(olda) + (next - prev);
    assert w[..i+1][..i] == w[..i];
    assert Sum(w[..i+1]) == Sum(w[..i]) + w[i];
    p := np;
    prev := next;
    i := i + 1;
  }
  assert w[..|w|] == w;
  assert p == S;
  DivMul(total, S);
  assert total * S == total * S;
  assert prev == total;
  assert Sum(a) == total;

  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == 0;
    ZeroLemma(S, a[k]);
  }

  forall i1, j1 | 0 <= i1 < |w| && 0 <= j1 < |w| && w[i1] == w[j1]
    ensures a[i1] - a[j1] <= 1
  {
    FairPair(S, a[i1], a[j1], total*w[i1]);
  }
}
