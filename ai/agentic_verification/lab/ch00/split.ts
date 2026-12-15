function split(total: number, n: number): number[] {
  const shares: number[] = Array(n).fill(Math.trunc(total / n));
  shares[0] += total % n;
  return shares;
}

console.log(split(1001, 3), split(-10, 3));
