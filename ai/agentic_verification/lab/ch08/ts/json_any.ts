// Ch 7 缺口二：JSON.parse 回傳 any，tsc strict 不吭聲
function allocate(total: number, weights: number[]): number[] {
  const wsum = weights.reduce((a, b) => a + b, 0);
  return weights.map((w) => Math.floor((total * w) / wsum));
}

const body = JSON.parse('{"amount": "1001", "weights": [1, 1, 1]}');
console.log(allocate(body.amount, body.weights));
