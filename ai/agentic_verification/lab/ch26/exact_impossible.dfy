// task/AllocateExact.dfy 的規格「同權重的人拿到完全相同的金額」是不可滿足的：
// total = 1、w = [1, 1] 時，a[0] == a[1] 且 a[0] + a[1] == 1 沒有整數解。
// 用一條引理讓 Dafny 證明這件事（結論是 false＝前提不可能同時成立）。
function Sum(s: seq<int>): int
{
  if |s| == 0 then 0 else Sum(s[..|s|-1]) + s[|s|-1]
}

lemma NoExactSplit(a: seq<int>)
  requires |a| == 2
  requires Sum(a) == 1
  requires a[0] == a[1]
  ensures false
{
  assert a[..1][..0] == [];        // 展開 Sum 兩層需要的序列相等提示
  assert Sum(a[..1]) == a[0];
  assert Sum(a) == a[0] + a[1];
}
