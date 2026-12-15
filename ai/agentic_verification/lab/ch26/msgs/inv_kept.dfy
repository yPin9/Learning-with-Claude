method CountUp(n: nat) returns (c: nat)
  ensures c == 2 * n
{
  c := 0;
  var i := 0;
  while i < n
    invariant 0 <= i <= n
    invariant c == 2 * i
  {
    c := c + 1;                        // 故意只加 1
    i := i + 1;
  }
}
