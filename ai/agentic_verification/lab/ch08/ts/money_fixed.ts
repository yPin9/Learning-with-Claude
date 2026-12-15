// money.ts 照 lint 訊息改寫之後
import { applyRate, formatCents, parseCents } from "./cents.ts";

const tip = (amountCents: number): number => applyRate(amountCents, 15, 100);

console.log(tip(1001), parseCents("19.99"), parseCents("1.15"), formatCents(1005));
console.log(applyRate(5, 1, 2), applyRate(15, 1, 10), applyRate(-5, 1, 2));
try {
  parseCents("12.345");
} catch (e) {
  console.log((e as Error).message);
}
