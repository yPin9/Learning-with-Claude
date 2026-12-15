include "Spec.dfy"

// Sum over an appended element.
lemma SumSnoc(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
  assert (s + [x])[|s|] == x;
}

// Sum of the prefix up to k+1 is the prefix up to k plus w[k].
lemma SumSlice(w: seq<int>, k: int)
  requires 0 <= k < |w|
  ensures Sum(w[..k + 1]) == Sum(w[..k]) + w[k]
{
  assert w[..k + 1] == w[..k] + [w[k]];
  SumSnoc(w[..k], w[k]);
}

// If -S < S*X < S then X == 0.
lemma Unit(S: int, X: int)
  requires S > 0
  requires -S < S * X < S
  ensures X == 0
{
  if X >= 1 { assert S * X >= S * 1; }
  if X <= -1 { assert S * X <= S * (-1); }
}

// If -S < S*X < 2S then X is 0 or 1.
lemma Two(S: int, X: int)
  requires S > 0
  requires -S < S * X < 2 * S
  ensures X == 0 || X == 1
{
  if X >= 2 { assert S * X >= S * 2; }
  if X <= -1 { assert S * X <= S * (-1); }
}

// (x*S)/S == x for S > 0.
lemma MulDivCancel(x: int, S: int)
  requires S > 0
  ensures (x * S) / S == x
{
  assert x * S == S * ((x * S) / S) + (x * S) % S;
  assert S * ((x * S) / S - x) == -((x * S) % S);
  Unit(S, (x * S) / S - x);
}

// 0 / S == 0 for S > 0.
lemma ZeroDiv(S: int)
  requires S > 0
  ensures 0 / S == 0
{
  assert S * (0 / S) == 0 - 0 % S;
  Unit(S, 0 / S);
}

// Bounds of floor division: S*(T/S) <= T < S*(T/S) + S for S > 0.
lemma DivBound(T: int, S: int)
  requires S > 0
  ensures S * (T / S) <= T < S * (T / S) + S
{
  assert T == S * (T / S) + T % S;
  assert 0 <= T % S < S;
}

// Quota bound for the step from prefix c to prefix c+v.
lemma QuotaStep(total: int, S: int, c: int, v: int)
  requires S > 0
  ensures S * (total * (c + v) / S - total * c / S) - S < total * v
  ensures total * v < S * (total * (c + v) / S - total * c / S) + S
{
  assert total * v == total * (c + v) - total * c;
  DivBound(total * (c + v), S);
  DivBound(total * c, S);
  assert S * (total * (c + v) / S - total * c / S)
      == S * (total * (c + v) / S) - S * (total * c / S);
}

// Floor splitting: floor((T+Q)/S) - floor(T/S) - floor(Q/S) is 0 or 1.
lemma FloorSplit(T: int, Q: int, S: int)
  requires S > 0
  ensures (T + Q) / S - T / S - Q / S == 0 || (T + Q) / S - T / S - Q / S == 1
{
  var h := (T + Q) / S;
  var g := T / S;
  var m := Q / S;
  DivBound(T + Q, S);
  DivBound(T, S);
  DivBound(Q, S);
  assert S * (h - g - m) == S * h - S * g - S * m;
  assert S * (h - g - m) <= (T + Q) - S * g - S * m;
  assert (T + Q) - S * g - S * m < 2 * S;
  assert S * (h - g - m) > (T + Q) - S - S * g - S * m;
  assert (T + Q) - S - S * g - S * m >= -S;
  Two(S, h - g - m);
}

// Each cumulative-rounding cell is within 1 of the floor of its exact quota.
lemma AlloCell(total: int, S: int, c: int, v: int)
  requires S > 0
  ensures total * (c + v) / S - total * c / S - total * v / S == 0
       || total * (c + v) / S - total * c / S - total * v / S == 1
{
  FloorSplit(total * c, total * v, S);
  assert total * c + total * v == total * (c + v);
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  a := [];
  var c := 0;
  var k := 0;

  ZeroDiv(Sum(w));
  assert total * c == 0;
  assert total * c / Sum(w) == 0;

  while k < |w|
    invariant 0 <= k <= |w|
    invariant |a| == k
    invariant c == Sum(w[..k])
    invariant Sum(a) == total * c / Sum(w)
    invariant forall i :: 0 <= i < k ==>
      Sum(w) * a[i] - Sum(w) < total * w[i] < Sum(w) * a[i] + Sum(w)
    invariant forall i :: 0 <= i < k ==>
      a[i] - total * w[i] / Sum(w) == 0 || a[i] - total * w[i] / Sum(w) == 1
  {
    SumSlice(w, k);
    QuotaStep(total, Sum(w), c, w[k]);
    AlloCell(total, Sum(w), c, w[k]);
    var nc := c + w[k];
    var ai := total * nc / Sum(w) - total * c / Sum(w);
    assert total * nc == total * (c + w[k]);
    SumSnoc(a, ai);
    a := a + [ai];
    c := nc;
    k := k + 1;
  }

  assert w[..|w|] == w;
  assert c == Sum(w);
  assert Sum(a) == total * Sum(w) / Sum(w);
  MulDivCancel(total, Sum(w));
  assert Sum(a) == total;
  assert |a| == |w|;

  forall i, j | 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j]
    ensures a[i] - a[j] <= 1
  {
    assert total * w[i] == total * w[j];
    assert total * w[i] / Sum(w) == total * w[j] / Sum(w);
    assert a[i] - total * w[i] / Sum(w) == 0 || a[i] - total * w[i] / Sum(w) == 1;
    assert a[j] - total * w[j] / Sum(w) == 0 || a[j] - total * w[j] / Sum(w) == 1;
  }

  forall k2 | 0 <= k2 < |w| && w[k2] == 0
    ensures a[k2] == 0
  {
    assert total * w[k2] == total * 0;
    assert Sum(w) * a[k2] - Sum(w) < total * w[k2] < Sum(w) * a[k2] + Sum(w);
    Unit(Sum(w), a[k2]);
  }
}
