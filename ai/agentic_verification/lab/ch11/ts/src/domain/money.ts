// domain 核心：金額一律用「分」的整數表示。
export type Cents = number & { readonly __brand: "Cents" };

export function cents(n: number): Cents {
  if (!Number.isInteger(n)) throw new RangeError(`not an integer: ${n}`);
  return n as Cents;
}
