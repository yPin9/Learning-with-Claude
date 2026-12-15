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

lemma MulNonneg(x: int, y: int)
  requires x >= 0 && y >= 0
  ensures x * y >= 0
{
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
}

// (t * W) / W == t for W > 0
lemma DivExact(t: int, W: int)
  requires W > 0
  ensures (t * W) / W == t
{
  var X := (t * W) / W;
  var d := X - t;
  assert t * W == W * X + (t * W) % W;
  assert 0 <= (t * W) % W < W;
  assert W * t == t * W;
  assert W * X == W * t + W * d;
  if d >= 1 {
    MulNonneg(W, d - 1);
    assert false;
  }
  if d <= -1 {
    MulNonneg(W, -1 - d);
    assert false;
  }
}

// For any integers T, P, c and W > 0:
// floor(T*(P+c)/W) - floor(T*P/W) is either floor(T*c/W) or floor(T*c/W) + 1.
lemma FloorStep(T: int, P: int, c: int, W: int)
  requires W > 0
  ensures (T * (P + c)) / W - (T * P) / W == (T * c) / W
       || (T * (P + c)) / W - (T * P) / W == (T * c) / W + 1
{
  var A := T * P;
  var B := T * c;
  assert T * (P + c) == A + B;
  var X := (A + B) / W;
  var qa := A / W;
  var qb := B / W;
  var S := qa + qb;
  var d := X - S;
  assert A == W * qa + A % W;
  assert B == W * qb + B % W;
  assert A + B == W * X + (A + B) % W;
  assert 0 <= A % W < W;
  assert 0 <= B % W < W;
  assert 0 <= (A + B) % W < W;
  assert W * S == W * qa + W * qb;
  assert W * X == W * S + W * d;
  // A + B = W*S + (A%W + B%W) < W*S + 2W, and A + B >= W*S
  assert W * X <= A + B;
  assert W * S <= A + B;
  assert A + B < W * X + W;
  assert W * d < 2 * W;
  assert W * d > -W;
  if d >= 2 {
    MulNonneg(W, d - 2);
    assert false;
  }
  if d <= -1 {
    MulNonneg(W, -1 - d);
    assert false;
  }
  assert d == 0 || d == 1;
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var n := |w|;
  var W := Sum(w);
  var res := new int[n];
  var p := 0;    // invariant: p == Sum(w[..i])
  var i := 0;

  while i < n
    invariant 0 <= i <= n
    invariant p == Sum(w[..i])
    invariant Sum(res[..i]) == (total * p) / W
    invariant forall k :: 0 <= k < i ==>
      (total * w[k]) / W <= res[k] <= (total * w[k]) / W + 1
  {
    assert w[..i + 1] == w[..i] + [w[i]];
    SumAppend(w[..i], w[i]);
    FloorStep(total, p, w[i], W);

    ghost var prev := res[..i];
    res[i] := (total * (p + w[i])) / W - (total * p) / W;
    assert res[..i] == prev;
    assert res[..i + 1] == prev + [res[i]];
    SumAppend(prev, res[i]);

    p := p + w[i];
    i := i + 1;
  }

  assert i == n;
  assert w[..n] == w;
  assert p == W;
  DivExact(total, W);
  assert (total * p) / W == total;

  a := res[..];
  assert a == res[..n];
  assert Sum(a) == total;

  forall i, j | 0 <= i < n && 0 <= j < n && w[i] == w[j]
    ensures a[i] - a[j] <= 1
  {
    assert (total * w[i]) / W <= a[i] <= (total * w[i]) / W + 1;
    assert (total * w[j]) / W <= a[j] <= (total * w[j]) / W + 1;
  }
}
