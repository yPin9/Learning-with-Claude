// 故意弄壞：alloc_full.dfy 的實作不變，加上第 5 條 quota 規格（每人介於精確份額的 floor 與 ceil 之間）。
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
  ensures forall k :: 0 <= k < |w| && w[k] == 0 ==> a[k] == 0
  ensures forall k :: 0 <= k < |w| ==> Sum(w) * a[k] - Sum(w) < total * w[k] < Sum(w) * a[k] + Sum(w)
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
    invariant ws * Sum(shares) + Pos(w[..i]) * (ws - 1) >= total * Sum(w[..i])
  {
    var x := total * w[i] / ws;
    Step(total, ws, w[..i], w[i], shares, x);
    assert Pos(w[..i] + [w[i]]) == Pos(w[..i]) + (if w[i] > 0 then 1 else 0);
    assert w[..i+1] == w[..i] + [w[i]];
    shares := shares + [x];
    i := i + 1;
  }
  assert w[..|w|] == w;
  var r := total - Sum(shares);
  RemainderBound(total, Sum(shares), ws, Pos(w));  // 證出 0 <= r <= 權重 > 0 的人數
  // 第二圈：零頭一人一個，只發給權重 > 0 的人
  a := [];
  i := 0;
  var given := 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant given == (if Pos(w[..i]) < r then Pos(w[..i]) else r)
    invariant forall k :: 0 <= k < i ==> a[k] - shares[k] in {0, 1}
    invariant forall k :: 0 <= k < i && w[k] == 0 ==> a[k] == shares[k]
    invariant Sum(a) == Sum(shares[..i]) + given
  {
    var extra := if w[i] > 0 && given < r then 1 else 0;
    assert w[..i+1] == w[..i] + [w[i]];
    PosAppend(w[..i], w[i]);
    SumAppend(a, shares[i] + extra);
    assert shares[..i+1] == shares[..i] + [shares[i]];
    SumAppend(shares[..i], shares[i]);
    a := a + [shares[i] + extra];
    given := given + extra;
    i := i + 1;
  }
  assert w[..|w|] == w;
  assert shares[..|w|] == shares;
}

lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
}

// 權重 > 0 的人數
function Pos(s: seq<int>): nat
{
  if |s| == 0 then 0 else Pos(s[..|s|-1]) + (if s[|s|-1] > 0 then 1 else 0)
}

lemma PosAppend(s: seq<int>, x: int)
  ensures Pos(s + [x]) == Pos(s) + (if x > 0 then 1 else 0)
{
  assert (s + [x])[..|s|] == s;
}

// 第一圈每一步：兩條上下界不變式保持成立
lemma Step(total: int, ws: int, p: seq<int>, wi: int, sh: seq<int>, x: int)
  requires ws > 0 && x == total * wi / ws
  requires ws * Sum(sh) <= total * Sum(p)
  requires wi >= 0
  requires ws * Sum(sh) + Pos(p) * (ws - 1) >= total * Sum(p)
  ensures ws * Sum(sh + [x]) <= total * Sum(p + [wi])
  ensures ws * Sum(sh + [x]) + Pos(p + [wi]) * (ws - 1) >= total * Sum(p + [wi])
{
  SumAppend(sh, x);
  SumAppend(p, wi);
  PosAppend(p, wi);
  DivBounds(total * wi, ws);
  Distrib(total, Sum(p), wi);
  Distrib(ws, Sum(sh), x);
  Distrib(ws - 1, Pos(p), 1);
  if wi == 0 { assert total * wi == 0; assert x == 0; }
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
  requires ws > 0 && n >= 0
  requires ws * S <= total * ws
  requires ws * S + n * (ws - 1) >= total * ws
  ensures 0 <= total - S <= n
{
  var q := total - S;
  Distrib(ws, S, q);            // ws * total == ws * S + ws * q
  assert ws * q <= n * (ws - 1);
  if q > n { MulMono(ws, n + 1, q); Distrib(ws, n, 1); }
  if q < 0 { MulMono(ws, q, 0); }
}

lemma MulMono(a: int, b: int, c: int)
  requires a >= 0 && b <= c
  ensures a * b <= a * c
{
}
