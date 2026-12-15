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

// Cumulative share of the first k people, rounded down.
function Cum(total: int, w: seq<int>, k: int): int
  requires 0 <= k <= |w|
  requires Sum(w) > 0
{
  (total * Sum(w[..k])) / Sum(w)
}

lemma SumSnoc(s: seq<int>, k: int)
  requires 0 <= k < |s|
  ensures Sum(s[..k+1]) == Sum(s[..k]) + s[k]
{
  assert s[..k+1][..k] == s[..k];
}

lemma CumZero(total: int, w: seq<int>)
  requires Sum(w) > 0
  ensures Cum(total, w, 0) == 0
{
  assert w[..0] == [];
  assert Sum(w[..0]) == 0;
  assert (total * 0) / Sum(w) == 0;
}

// (a*b)/b == a for b > 0 (Euclidean division).
lemma MulDivCancel(a: int, b: int)
  requires b > 0
  ensures (a * b) / b == a
{
  var q := (a * b) / b;
  var r := (a * b) % b;
  assert b * (a - q) == r;
  if a - q >= 1 { assert b * (a - q) >= b; }
  if a - q <= -1 { assert b * (a - q) <= -b; }
}

// floor((A+B)/W) is floor(A/W) + floor(B/W) or that plus 1, for W > 0.
lemma FloorSplit(A: int, B: int, W: int)
  requires W > 0
  ensures (A + B) / W == A / W + B / W || (A + B) / W == A / W + B / W + 1
{
  var p := A / W;
  var s := A % W;
  var q := B / W;
  var r := B % W;
  var x := (A + B) / W;
  var t := (A + B) % W;
  var k := x - p - q;
  // A + B == W*x + t, A == W*p + s, B == W*q + r  =>  W*k == s + r - t
  assert W * k == s + r - t;
  // 0 <= s, r, t < W  =>  -W < s + r - t < 2W
  if k >= 2 { assert W * k >= 2 * W; }
  if k <= -1 { assert W * k <= -W; }
}

lemma StepBounds(total: int, w: seq<int>, i: int)
  requires Sum(w) > 0
  requires 0 <= i < |w|
  ensures Cum(total, w, i + 1) - Cum(total, w, i) == (total * w[i]) / Sum(w)
       || Cum(total, w, i + 1) - Cum(total, w, i) == (total * w[i]) / Sum(w) + 1
{
  SumSnoc(w, i);
  var W := Sum(w);
  var P := Sum(w[..i]);
  var A := total * P;
  var B := total * w[i];
  assert Sum(w[..i + 1]) == P + w[i];
  assert total * Sum(w[..i + 1]) == A + B;
  FloorSplit(A, B, W);
}

lemma SumTelescope(total: int, w: seq<int>, a: seq<int>, k: int)
  requires Sum(w) > 0
  requires |a| == |w|
  requires forall j :: 0 <= j < |w| ==> a[j] == Cum(total, w, j + 1) - Cum(total, w, j)
  requires 0 <= k <= |w|
  ensures Sum(a[..k]) == Cum(total, w, k) - Cum(total, w, 0)
  decreases k
{
  if k > 0 {
    SumTelescope(total, w, a, k - 1);
    SumSnoc(a, k - 1);
  } else {
    assert a[..0] == [];
  }
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  a := seq(|w|, i requires 0 <= i < |w| => Cum(total, w, i + 1) - Cum(total, w, i));

  SumTelescope(total, w, a, |w|);
  CumZero(total, w);
  assert w[..|w|] == w;
  assert a[..|a|] == a;
  MulDivCancel(total, Sum(w));
  assert Cum(total, w, |w|) == total;
  assert Sum(a) == total;

  forall i, j | 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j]
    ensures a[i] - a[j] <= 1
  {
    StepBounds(total, w, i);
    StepBounds(total, w, j);
  }
}
