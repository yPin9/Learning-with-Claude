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

// Cumulative share: floor(total * (sum of first k weights) / W).
function Cum(total: int, w: seq<int>, W: int, k: int): int
  requires 0 <= k <= |w|
  requires W > 0
{
  (total * Sum(w[..k])) / W
}

lemma MulLe(c: int, x: int, y: int)
  requires c >= 0
  requires x <= y
  ensures c * x <= c * y
{}

lemma SumSplit(s: seq<int>, k: int)
  requires 0 <= k < |s|
  ensures Sum(s[..k+1]) == Sum(s[..k]) + s[k]
{
  assert s[..k+1][..k] == s[..k];
  assert s[..k+1][k] == s[k];
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
  assert (s + [x])[|s|] == x;
}

lemma MulDivCancel(t: int, W: int)
  requires W > 0
  ensures (t * W) / W == t
{
  var q := (t * W) / W;
  var r := (t * W) % W;
  assert t * W == W * q + r;
  assert 0 <= r < W;
  assert W * (t - q) == r;
  if t - q >= 1 {
    MulLe(W, 1, t - q);
    assert W * (t - q) >= W;
    assert false;
  }
  if t - q <= -1 {
    MulLe(W, t - q, -1);
    assert W * (t - q) <= -W;
    assert false;
  }
}

lemma ZeroDiv(W: int)
  requires W > 0
  ensures 0 / W == 0
{
  MulDivCancel(0, W);
}

// floor((x+b)/W) - floor(x/W) - floor(b/W) is 0 or 1.
lemma FloorStep(x: int, b: int, W: int)
  requires W > 0
  ensures 0 <= (x + b) / W - x / W - b / W <= 1
{
  var qx := x / W;
  var qb := b / W;
  var qy := (x + b) / W;
  assert W * qx <= x < W * qx + W;
  assert W * qb <= b < W * qb + W;
  assert W * qy <= x + b < W * qy + W;
  if qy < qx + qb {
    MulLe(W, qy + 1, qx + qb);
    assert W * (qy + 1) == W * qy + W;
    assert W * (qx + qb) == W * qx + W * qb;
    assert false;
  }
  if qy > qx + qb + 1 {
    MulLe(W, qx + qb + 2, qy);
    assert W * (qx + qb + 2) == W * qx + W * qb + 2 * W;
    assert false;
  }
}

// The i-th increment of the cumulative shares is floor(total*w[i]/W) or that plus one.
lemma Step(total: int, w: seq<int>, W: int, i: int)
  requires W > 0
  requires 0 <= i < |w|
  ensures 0 <= Cum(total, w, W, i+1) - Cum(total, w, W, i) - (total * w[i]) / W <= 1
{
  SumSplit(w, i);
  var x := total * Sum(w[..i]);
  var b := total * w[i];
  assert total * Sum(w[..i+1]) == x + b;
  FloorStep(x, b, W);
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var W := Sum(w);
  var n := |w|;
  ZeroDiv(W);
  a := [];
  var i := 0;
  while i < n
    invariant 0 <= i <= n
    invariant |a| == i
    invariant W == Sum(w) && W > 0
    invariant forall k :: 0 <= k < i ==> a[k] == Cum(total, w, W, k+1) - Cum(total, w, W, k)
    invariant forall k :: 0 <= k < i ==> 0 <= a[k] - (total * w[k]) / W <= 1
    invariant Sum(a) == Cum(total, w, W, i)
    decreases n - i
  {
    Step(total, w, W, i);
    var v := Cum(total, w, W, i+1) - Cum(total, w, W, i);
    SumAppend(a, v);
    a := a + [v];
    i := i + 1;
  }
  assert w[..n] == w;
  assert Sum(w[..n]) == W;
  MulDivCancel(total, W);
  assert Cum(total, w, W, n) == total;
  assert Sum(a) == total;

  forall p, q | 0 <= p < |w| && 0 <= q < |w| && w[p] == w[q]
    ensures a[p] - a[q] <= 1
  {
    assert 0 <= a[p] - (total * w[p]) / W <= 1;
    assert 0 <= a[q] - (total * w[q]) / W <= 1;
    assert (total * w[p]) / W == (total * w[q]) / W;
  }
}
