export {};
// tabsplit 的 allocate 移植成 TypeScript（同樣把零頭全給第一個人）
function allocate(total: number, weights: number[]): number[] {
  const wsum = weights.reduce((a, b) => a + b, 0);
  const shares = weights.map((w) => Math.floor((total * w) / wsum));
  const remainder = total - shares.reduce((a, b) => a + b, 0);
  shares[0] += remainder;
  return shares;
}

// 從 JSON 進來的資料：JSON.parse 的回傳型別是 any
const body = JSON.parse('{"amount": "1001", "weights": [1, 1, 1]}');
console.log(allocate(body.amount, body.weights));
console.log(allocate(1001, []));
