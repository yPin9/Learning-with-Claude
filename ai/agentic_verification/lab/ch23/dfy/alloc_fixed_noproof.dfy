include "alloc_b1.dfy"

// 修正版：零頭逐一 +1 給權重 > 0 的人。程式是對的（PBT、CrossHair、Kani 都沒找到反例），
// 但我們沒有寫任何關於 Sum、Fair 的迴圈不變式。
method AllocateFixed(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0 && forall i :: 0 <= i < |w| ==> w[i] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var ws := Sum(w);
  a := seq(|w|, i requires 0 <= i < |w| => total * w[i] / ws);
  var rem := total - Sum(a);
  var i := 0;
  while i < |w|
    invariant 0 <= i <= |w| && |a| == |w|
  {
    if rem > 0 && w[i] > 0 {
      a := a[i := a[i] + 1];
      rem := rem - 1;
    }
    i := i + 1;
  }
}
