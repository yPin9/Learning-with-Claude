// Dafny 基本元件：function、ghost、lemma、decreases、while + invariant
function Sum(s: seq<int>): int
  decreases |s|          // 遞迴量度：每次遞迴 |s| 變小（Dafny 會自己猜，這裡寫出來）
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

// 引理：證明「接一個元素，總和加上它」。證明本體是一個 assert 提示。
lemma SumAppend(s: seq<int>, x: int)
  ensures Sum(s + [x]) == Sum(s) + x
{
  assert (s + [x])[..|s|] == s;
}

method SumLoop(a: seq<int>) returns (total: int)
  ensures total == Sum(a)
{
  total := 0;
  var i := 0;
  while i < |a|
    invariant 0 <= i <= |a|
    invariant total == Sum(a[..i])
  {
    ghost var before := a[..i];        // ghost：只給驗證器看，編譯後不存在
    assert a[..i+1] == before + [a[i]];
    total := total + a[i];
    i := i + 1;
  }
  assert a[..|a|] == a;
}
