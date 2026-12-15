method SumLoop(a: seq<int>) returns (total: int)
{
  total := 0;
  var i := 1;                          // 故意從 1 開始
  while i <= |a|
    invariant 0 <= i <= |a|
  {
    total := total + a[i - 1];
    i := i + 1;
  }
}
