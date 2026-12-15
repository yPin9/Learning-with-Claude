lemma DivBounds(x: int, d: int)
  requires d > 0
  ensures d * (x / d) <= x
{
}

method Share(total: int, w: int, ws: int) returns (s: int)
{
  DivBounds(total * w, ws);            // 呼叫端沒保證 ws > 0
  s := total * w / ws;
}
