// 按比例版（largest-remainder 的精神）：零頭只發給「份額有小數」的人。再加第 5 條規格：每人介於自己精確份額的 floor 與 ceil 之間。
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
  // 第 5 條（quota）：floor(精確份額) <= a[k] <= ceil(精確份額)，乘開成整數不等式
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
    invariant ws * Sum(shares) + NZ(total, w[..i], ws) * (ws - 1) >= total * Sum(w[..i])
  {
    var x := total * w[i] / ws;
    Step(total, ws, w[..i], w[i], shares, x);
    NZAppend(total, w[..i], w[i], ws);
    assert w[..i+1] == w[..i] + [w[i]];
    shares := shares + [x];
    i := i + 1;
  }
  assert w[..|w|] == w;
  var r := total - Sum(shares);
  RemainderBound(total, Sum(shares), ws, NZ(total, w, ws));  // 0 <= r <= 份額有小數的人數
  // 第二圈：零頭一人一個，只發給份額有小數的人
  a := [];
  i := 0;
  var given := 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant given == (if NZ(total, w[..i], ws) < r then NZ(total, w[..i], ws) else r)
    invariant forall k :: 0 <= k < i ==> a[k] - shares[k] in {0, 1}
    invariant forall k :: 0 <= k < i && a[k] != shares[k] ==> total * w[k] % ws != 0
    invariant Sum(a) == Sum(shares[..i]) + given
  {
    var extra := if total * w[i] % ws != 0 && given < r then 1 else 0;
    assert w[..i+1] == w[..i] + [w[i]];
    NZAppend(total, w[..i], w[i], ws);
    SumAppend(a, shares[i] + extra);
    assert shares[..i+1] == shares[..i] + [shares[i]];
    SumAppend(shares[..i], shares[i]);
    a := a + [shares[i] + extra];
    given := given + extra;
    i := i + 1;
  }
  assert w[..|w|] == w;
  assert shares[..|w|] == shares;
  forall k | 0 <= k < |w|
    ensures ws * a[k] - ws < total * w[k] < ws * a[k] + ws
  {
    Quota(total * w[k], ws, shares[k], a[k] - shares[k]);
  }
  forall k | 0 <= k < |w| && w[k] == 0
    ensures a[k] == 0
  {
    assert total * w[k] == 0;
  }
}

// 份額有小數（total*w[k] 不整除 ws）的人數
function NZ(total: int, s: seq<int>, ws: int): nat
  requires ws > 0
{
  if |s| == 0 then 0 else NZ(total, s[..|s|-1], ws) + (if total * s[|s|-1] % ws != 0 then 1 else 0)
}

lemma NZAppend(total: int, s: seq<int>, x: int, ws: int)
  requires ws > 0
  ensures NZ(total, s + [x], ws) == NZ(total, s, ws) + (if total * x % ws != 0 then 1 else 0)
{
  assert (s + [x])[..|s|] == s;
}

// 單一個人：份額 q = x / d，多拿 e（0 或 1，只有整除不了時才可能是 1）就落在 floor 與 ceil 之間
lemma Quota(x: int, d: int, q: int, e: int)
  requires d > 0 && q == x / d && e in {0, 1} && (e == 1 ==> x % d != 0)
  ensures d * (q + e) - d < x < d * (q + e) + d
{
  DivMod(x, d);
  Distrib(d, q, e);
  if e == 1 { Distrib(d, q, 1); }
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
  requires ws * Sum(sh) + NZ(total, p, ws) * (ws - 1) >= total * Sum(p)
  ensures ws * Sum(sh + [x]) <= total * Sum(p + [wi])
  ensures ws * Sum(sh + [x]) + NZ(total, p + [wi], ws) * (ws - 1) >= total * Sum(p + [wi])
{
  SumAppend(sh, x);
  SumAppend(p, wi);
  NZAppend(total, p, wi, ws);
  var X := total * wi;
  var m := X % ws;
  DivMod(X, ws);
  Distrib(total, Sum(p), wi);
  Distrib(ws, Sum(sh), x);
  var n := NZ(total, p, ws);
  if m != 0 {
    Distrib(ws - 1, n, 1);
    assert NZ(total, p + [wi], ws) * (ws - 1) == n * (ws - 1) + (ws - 1);
  } else {
    assert NZ(total, p + [wi], ws) == n;
  }
}

lemma DivMod(x: int, d: int)
  requires d > 0
  ensures x == d * (x / d) + x % d && 0 <= x % d < d
{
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
