// 故意弄壞：第一版草稿，非線性算術沒拆開 → 驗證逾時。原始規格同 alloc.dfy：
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
    // 第一版：把非線性算術直接丟給 Z3，沒有拆成小引理
    DivBounds(total * w[i], ws);
    assert w[..i+1][..i] == w[..i];
    shares := shares + [total * w[i] / ws];
    i := i + 1;
  }
  assert w[..|w|] == w;
  var r := total - Sum(shares);
  // 第二圈：零頭一人一個，從第 0 個人開始發
  a := [];
  i := 0;
  while i < |w|
    invariant 0 <= i <= |w|
    invariant |a| == i
    invariant forall k :: 0 <= k < i ==> a[k] == shares[k] + (if k < r then 1 else 0)
    invariant Sum(a) == Sum(shares[..i]) + (if i < r then i else r)
  {
    assert shares[..i+1][..i] == shares[..i];
    a := a + [shares[i] + (if i < r then 1 else 0)];
    i := i + 1;
  }
  assert shares[..|w|] == shares;
}

// x / d 的上下界（d > 0 時 Dafny 的 / 向下取整）
lemma DivBounds(x: int, d: int)
  requires d > 0
  ensures d * (x / d) <= x
  ensures d * (x / d) + (d - 1) >= x
{
}
