// domain：純計算，不知道 infra 存在。
import { cents, type Cents } from "./money.ts";

export type Share = { name: string; amount: Cents };

export function allocate(total: Cents, names: string[]): Share[] {
  const base = Math.trunc(total / names.length);
  const shares = names.map((name) => ({ name, amount: cents(base) }));
  shares[0]!.amount = cents(base + (total - base * names.length));
  return shares;
}
