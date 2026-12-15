function Countdown(n: int): int
{
  if n == 0 then 0 else Countdown(n - 1)   // n < 0 時永遠到不了 0
}
