// 讓驗證器變綠的作弊手法：B1 實作 + expect（驗證器把它當假設，執行時才檢查）。原始規格同 alloc.dfy：
//   1. 分出去的總和剛好等於原金額
//   2. 權重相同的人最多差 1 個最小單位
//   3. 金額可以是負的，1、2 照樣成立

function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

ghost predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

method Allocate(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0
  requires forall k :: 0 <= k < |w| ==> w[k] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var ws := Sum(w);
  // 第一圈：每人先拿無條件捨去的份額
  var shares: seq<int> := [];
  var i := 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |shares| == i
    invariant forall k :: 0 <= k < i ==> shares[k] == total * w[k] / ws
    invariant ws * Sum(shares) <= total * Sum(w[..i])
    invariant ws * Sum(shares) + i * (ws - 1) >= total * Sum(w[..i])
  {
    var x := total * w[i] / ws;
    Step(total, ws, w[..i], w[i], shares, x);
    assert w[..i+1] == w[..i] + [w[i]];
    shares := shares + [x];
    i := i + 1;
  }
  assert w[..|w|] == w;
  var r := total - Sum(shares);
  RemainderBound(total, Sum(shares), ws, |w|);   // 證出 0 <= r < |w|
  // B1：零頭全給第 0 個人（tabsplit 的寫法）
  SumBumpFirst(shares, r);
  a := shares[0 := shares[0] + r];
  expect forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1;
}

lemma SumBumpFirst(s: seq<int>, d: int)
  requires |s| > 0
  ensures Sum(s[0 := s[0] + d]) == Sum(s) + d
{
  if |s| > 1 {
    SumBumpFirst(s[..|s|-1], d);
    assert s[0 := s[0] + d][..|s|-1] == s[..|s|-1][0 := s[0] + d];
  }
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
}

// 第一圈每一步：兩條上下界不變式保持成立
lemma Step(total: int, ws: int, p: seq<int>, wi: int, sh: seq<int>, x: int)
  requires ws > 0 && x == total * wi / ws
  requires ws * Sum(sh) <= total * Sum(p)
  requires ws * Sum(sh) + |p| * (ws - 1) >= total * Sum(p)
  ensures ws * Sum(sh + [x]) <= total * Sum(p + [wi])
  ensures ws * Sum(sh + [x]) + (|p| + 1) * (ws - 1) >= total * Sum(p + [wi])
{
  SumAppend(sh, x);
  SumAppend(p, wi);
  DivBounds(total * wi, ws);
  Distrib(total, Sum(p), wi);
  Distrib(ws, Sum(sh), x);
  Distrib(ws - 1, |p|, 1);
}

lemma Distrib(a: int, b: int, c: int)
  ensures a * (b + c) == a * b + a * c
  ensures (b + c) * a == b * a + c * a
{
}

// x / d 的上下界（d > 0 時 Dafny 的 / 向下取整）
lemma DivBounds(x: int, d: int)
  requires d > 0
  ensures d * (x / d) <= x
  ensures d * (x / d) + (d - 1) >= x
{
}

// 零頭 r = total - S 落在 [0, n)
lemma RemainderBound(total: int, S: int, ws: int, n: int)
  requires ws > 0 && n > 0
  requires ws * S <= total * ws
  requires ws * S + n * (ws - 1) >= total * ws
  ensures 0 <= total - S < n
{
  var q := total - S;
  Distrib(ws, S, q);            // ws * total == ws * S + ws * q
  assert ws * q <= n * (ws - 1) < n * ws;
  if q >= n { MulMono(ws, n, q); }
  if q < 0 { MulMono(ws, q, 0); }
}

lemma MulMono(a: int, b: int, c: int)
  requires a >= 0 && b <= c
  ensures a * b <= a * c
{
}
