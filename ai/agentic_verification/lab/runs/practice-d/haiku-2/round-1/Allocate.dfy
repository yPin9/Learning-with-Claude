include "Spec.dfy"

// S * k >= 0 for S > 0 and k >= 0.
lemma MulNonneg(S: int, k: int)
  requires S > 0 && k >= 0
  ensures S * k >= 0
{
}

// (x * S) / S == x for S > 0.
lemma DivMulCancel(S: int, x: int)
  requires S > 0
  ensures (x * S) / S == x
{
  var q := (x * S) / S;
  var r := (x * S) % S;
  assert x * S == S * q + r;
  assert 0 <= r < S;
  assert S * (x - q) == r;
  if x - q >= 1 {
    MulNonneg(S, x - q - 1);
    assert S * (x - q - 1) == S * (x - q) - S;
    assert false;
  }
  if x - q <= -1 {
    MulNonneg(S, -(x - q) - 1);
    assert S * (-(x - q) - 1) == -S * (x - q) - S;
    assert false;
  }
}

// Two quota-satisfying values for the same target T differ by at most 1.
lemma FairPair(S: int, T: int, x: int, y: int)
  requires S > 0
  requires S * x - S < T < S * x + S
  requires S * y - S < T < S * y + S
  ensures x - y <= 1
{
  if x - y >= 2 {
    MulNonneg(S, x - y - 2);
    assert S * (x - y - 2) == S * x - S * y - 2 * S;
    assert S * x - S * y < 2 * S;
    assert false;
  }
}

// A zero-weight entry with quota interval (-S, S) must be zero.
lemma ZeroLemma(S: int, x: int)
  requires S > 0
  requires S * x - S < 0 < S * x + S
  ensures x == 0
{
  if x >= 1 {
    MulNonneg(S, x - 1);
    assert S * (x - 1) == S * x - S;
    assert false;
  }
  if x <= -1 {
    MulNonneg(S, -x - 1);
    assert S * (-x - 1) == -S * x - S;
    assert false;
  }
}

lemma SumPrefixStep(s: seq<int>, i: int)
  requires 0 <= i < |s|
  ensures Sum(s[..i + 1]) == Sum(s[..i]) + s[i]
{
  var t := s[..i + 1];
  assert |t| == i + 1;
  assert t[..i] == s[..i];
  assert t[i] == s[i];
  assert t[..|t| - 1] == s[..i];
  assert t[|t| - 1] == s[i];
  assert Sum(t) == Sum(t[..|t| - 1]) + t[|t| - 1];
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  var t := s + [x];
  assert |t| == |s| + 1;
  assert t[..|t| - 1] == s;
  assert t[|t| - 1] == x;
  assert Sum(t) == Sum(t[..|t| - 1]) + t[|t| - 1];
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  // Cumulative-rounding allocation: a[i] = floor(total*P_{i+1}/S) - floor(total*P_i/S),
  // where P_i is the prefix sum of w and S = Sum(w).
  var n := |w|;
  var S := Sum(w);
  assert S > 0;
  var P := 0;
  var prevE := 0;
  a := [];
  var i := 0;

  assert Sum(w[..0]) == 0;
  assert Sum(a) == 0;
  DivMulCancel(S, 0);
  assert P == 0;
  assert (total * P) / S == 0;

  while i < n
    invariant 0 <= i <= n
    invariant n == |w|
    invariant S == Sum(w)
    invariant |a| == i
    invariant P == Sum(w[..i])
    invariant prevE == (total * P) / S
    invariant Sum(a) == prevE
    invariant forall k :: 0 <= k < i ==> S * a[k] - S < total * w[k] < S * a[k] + S
    invariant forall k, j :: 0 <= k < i && 0 <= j < i && w[k] == w[j] ==> a[k] - a[j] <= 1
  {
    var wi := w[i];
    var P0 := P;
    var E0 := prevE;
    assert E0 == (total * P0) / S;
    SumPrefixStep(w, i);
    P := P0 + wi;
    assert P == Sum(w[..i + 1]);
    var E := (total * P) / S;
    var b := E - E0;

    assert total * P0 == S * E0 + (total * P0) % S;
    assert total * P == S * E + (total * P) % S;
    assert total * P == total * P0 + total * wi;
    assert S * b == S * E - S * E0;
    assert S * b - S < total * wi < S * b + S;

    // Equal weights get allocations differing by at most 1 (new entry vs old entries).
    forall k | 0 <= k < i && w[k] == wi
      ensures b - a[k] <= 1 && a[k] - b <= 1
    {
      assert total * w[k] == total * wi;
      FairPair(S, total * wi, a[k], b);
      FairPair(S, total * wi, b, a[k]);
    }

    var a0 := a;
    SumAppend(a0, b);
    a := a + [b];
    assert |a| == i + 1;
    assert forall k :: 0 <= k < i ==> a[k] == a0[k];
    assert a[i] == b;

    forall k | 0 <= k < i + 1
      ensures S * a[k] - S < total * w[k] < S * a[k] + S
    {
      if k == i {
        assert a[k] == b;
      } else {
        assert a[k] == a0[k];
      }
    }

    forall k, j | 0 <= k < i + 1 && 0 <= j < i + 1 && w[k] == w[j]
      ensures a[k] - a[j] <= 1
    {
      if k == i && j == i {
      } else if k == i {
        assert a[k] == b;
        assert a[j] == a0[j];
        assert w[j] == wi;
        assert b - a0[j] <= 1;
      } else if j == i {
        assert a[j] == b;
        assert a[k] == a0[k];
        assert w[k] == wi;
        assert a0[k] - b <= 1;
      } else {
        assert a[k] == a0[k];
        assert a[j] == a0[j];
      }
    }

    prevE := E;
    i := i + 1;
    assert P == Sum(w[..i]);
  }

  assert i == n;
  assert w[..n] == w;
  assert P == Sum(w);
  assert P == S;
  DivMulCancel(S, total);
  assert prevE == total;
  assert Sum(a) == total;

  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == 0;
    assert S * a[k] - S < total * w[k] < S * a[k] + S;
    ZeroLemma(S, a[k]);
  }
}
