// domain：依權重分攤。agent 在「幫分帳加稽核紀錄」的 PR 裡加了第一行 import。
import { audit } from "../infra/audit.ts";
import { cents, type Cents } from "./money.ts";

export type Share = { name: string; amount: Cents };

export function allocate(total: Cents, names: string[]): Share[] {
  const base = Math.trunc(total / names.length);
  const shares = names.map((name) => ({ name, amount: cents(base) }));
  shares[0]!.amount = cents(base + (total - base * names.length));
  audit(shares);
  return shares;
}
