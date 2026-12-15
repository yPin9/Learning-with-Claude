// 練習 D 參考解答：累積捨入（cumulative rounding）。
// a[i] = floor(total * P(i+1) / S) - floor(total * P(i) / S)，P(i) = 前 i 個人的權重和、S = Sum(w)。
//   總和：伸縮和，Sum(a) = floor(total * S / S) - floor(0) = total
//   quota：floor(x + e) - floor(x) 一定落在 floor(e) 與 ceil(e) 之間（Step 引理）
//   公平、權重 0 拿 0：都由 quota 推出（QuotaImplies 引理），不用另外證
include "Spec.dfy"

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires Pre(total, w)
  ensures Post(total, w, a)
{
  var ws := Sum(w);
  a := [];
  var prefix, prev, i := 0, 0, 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant prefix == Sum(w[..i])
    invariant prev == total * prefix / ws
    invariant Sum(a) == prev
    invariant forall k :: 0 <= k < i ==> ws * a[k] - ws < total * w[k] < ws * a[k] + ws
  {
    var next := total * (prefix + w[i]) / ws;
    Step(total * prefix, total * w[i], ws);
    Distrib(total, prefix, w[i]);
    SumAppend(a, next - prev);
    assert w[..i+1] == w[..i] + [w[i]];
    SumAppend(w[..i], w[i]);
    a := a + [next - prev];
    prefix, prev, i := prefix + w[i], next, i + 1;
  }
  assert w[..|w|] == w;
  MulCancel(total, ws);     // 迴圈結束時 prev == total * ws / ws == total
  QuotaImplies(total, w, a);
}

// 累積捨入的一步：(X+E)/d - X/d 落在 E/d 的 floor 與 ceil 之間（乘開成整數不等式）
lemma Step(X: int, E: int, d: int)
  requires d > 0
  ensures d * ((X + E) / d - X / d) - d < E < d * ((X + E) / d - X / d) + d
{
  DivMod(X, d);
  DivMod(X + E, d);
  Distrib(d, (X + E) / d, -(X / d));
}

// quota 推得出公平與權重 0 拿 0：同權重 → 同一個精確份額 → 都在同一組 floor/ceil 之間
lemma QuotaImplies(total: int, w: seq<int>, a: seq<int>)
  requires Pre(total, w) && |a| == |w| && Quota(total, w, a)
  ensures Fair(w, a) && ZeroGetsZero(w, a)
{
  var s := Sum(w);
  forall i, j | 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j]
    ensures a[i] - a[j] <= 1
  {
    if a[i] - a[j] >= 2 { MulMono(s, 2, a[i] - a[j]); }
  }
  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == 0;
    if a[k] >= 1 { MulMono(s, 1, a[k]); }
    if a[k] <= -1 { MulMono(s, a[k], -1); }
  }
}

// d > 0 時 Dafny 的 / 向下取整（歐幾里得除法）
lemma DivMod(x: int, d: int)
  requires d > 0
  ensures d * (x / d) <= x < d * (x / d) + d
{
}

lemma MulCancel(t: int, d: int)
  requires d > 0
  ensures t * d / d == t
{
  DivMod(t * d, d);
  var q := t * d / d;
  if q < t { MulMono(d, q + 1, t); Distrib(d, q, 1); }
  if q > t { MulMono(d, t + 1, q); Distrib(d, t, 1); }
}

lemma Distrib(a: int, b: int, c: int)
  ensures a * (b + c) == a * b + a * c
{
}

lemma MulMono(a: int, b: int, c: int)
  requires a >= 0 && b <= c
  ensures a * b <= a * c
{
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
}
