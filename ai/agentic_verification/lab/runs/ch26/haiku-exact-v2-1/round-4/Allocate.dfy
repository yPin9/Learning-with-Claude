// Split `total` (an amount in minor currency units, may be negative) among
// people according to non-negative integer weights.

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

// Changed from exact equality: exact equality is unsatisfiable in general
// (e.g. w = [1, 1], total = 1). Equal weights now receive amounts differing by at most 1.
ghost predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1 && a[j] - a[i] <= 1
}

// Cumulative target after the first k weights: floor(total * prefixWeight / S).
function Cum(total: int, w: seq<int>, k: int): int
  requires 0 <= k <= |w|
  requires Sum(w) > 0
{
  (total * Sum(w[..k])) / Sum(w)
}

lemma SumSnoc(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
  assert (s + [x])[|s|] == x;
}

lemma SumPrefixStep(w: seq<int>, k: int)
  requires 0 <= k < |w|
  ensures Sum(w[..k+1]) == Sum(w[..k]) + w[k]
{
  assert w[..k+1] == w[..k] + [w[k]];
  SumSnoc(w[..k], w[k]);
}

// x >= 0 and y >= 0 implies x * y >= 0 (by induction on y).
lemma MulNonneg(x: int, y: int)
  requires x >= 0 && y >= 0
  ensures x * y >= 0
  decreases y
{
  if y > 0 {
    MulNonneg(x, y - 1);
  }
}

// If 0 <= r < S then (S*Y + r) / S == Y.
lemma DivUnique(S: int, Y: int, r: int)
  requires S > 0
  requires 0 <= r < S
  ensures (S * Y + r) / S == Y
{
  var Q := (S * Y + r) / S;
  assert S * Q <= S * Y + r < S * Q + S;
  if Q >= Y + 1 {
    MulNonneg(S, Q - Y - 1);
  }
  if Q <= Y - 1 {
    MulNonneg(S, Y - 1 - Q);
  }
}

lemma DivAddMul(S: int, X: int, t: int)
  requires S > 0
  ensures (S * X + t) / S == X + t / S
{
  var q := t / S;
  var r := t % S;
  assert t == S * q + r;
  assert 0 <= r < S;
  DivUnique(S, X + q, r);
  assert S * X + t == S * (X + q) + r;
  assert (S * X + t) / S == (S * (X + q) + r) / S;
}

lemma MulDivCancel(a: int, b: int)
  requires b > 0
  ensures (a * b) / b == a
{
  var q := (a * b) / b;
  assert b * q <= a * b < b * q + b;
  assert a * b == b * a;
  if q >= a + 1 {
    MulNonneg(b, q - a - 1);
  }
  if q <= a - 1 {
    MulNonneg(b, a - 1 - q);
  }
}

// floor((T*P + T*v)/S) - floor(T*P/S) is floor(T*v/S) or floor(T*v/S) + 1.
lemma FloorDiff(T: int, P: int, v: int, S: int)
  requires S > 0
  ensures (T * (P + v)) / S - (T * P) / S == (T * v) / S
       || (T * (P + v)) / S - (T * P) / S == (T * v) / S + 1
{
  var q := (T * v) / S;
  var r := (T * v) % S;
  assert S * q + r == T * v;
  assert 0 <= r < S;

  var m := (T * P) / S;
  var s0 := (T * P) % S;
  assert S * m + s0 == T * P;
  assert 0 <= s0 < S;

  var t := s0 + r;
  assert T * (P + v) == S * (m + q) + t;
  assert 0 <= t < 2 * S;

  DivAddMul(S, m + q, t);
  assert (S * (m + q) + t) / S == (m + q) + t / S;
  assert 0 <= t / S <= 1;
  assert (T * (P + v)) / S == m + q + t / S;
  assert (T * P) / S == m;
}

lemma CumStep(total: int, w: seq<int>, i: int)
  requires 0 <= i < |w|
  requires Sum(w) > 0
  requires w[i] >= 0
  ensures Cum(total, w, i+1) - Cum(total, w, i) == (total * w[i]) / Sum(w)
       || Cum(total, w, i+1) - Cum(total, w, i) == (total * w[i]) / Sum(w) + 1
{
  SumPrefixStep(w, i);
  var P := Sum(w[..i]);
  assert Sum(w[..i+1]) == P + w[i];
  FloorDiff(total, P, w[i], Sum(w));
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  assert w[..0] == [];
  assert w[..|w|] == w;
  MulDivCancel(total, Sum(w));

  a := [];
  var k := 0;
  while k < |w|
    invariant 0 <= k <= |w|
    invariant |a| == k
    invariant Sum(a) == Cum(total, w, k) - Cum(total, w, 0)
    invariant forall i :: 0 <= i < k ==> a[i] == Cum(total, w, i+1) - Cum(total, w, i)
  {
    CumStep(total, w, k);
    var x := Cum(total, w, k+1) - Cum(total, w, k);
    SumSnoc(a, x);
    a := a + [x];
    k := k + 1;
  }

  assert Cum(total, w, 0) == 0;
  assert Cum(total, w, |w|) == total;

  forall i, j | 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j]
    ensures a[i] - a[j] <= 1 && a[j] - a[i] <= 1
  {
    CumStep(total, w, i);
    CumStep(total, w, j);
  }
}
