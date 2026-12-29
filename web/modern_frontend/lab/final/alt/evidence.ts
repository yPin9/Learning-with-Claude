// 給檢查器用的另一份正確版本。課程已經替 13 個問題寫好重現，這裡直接引用。你的稽核要自己寫，形狀看 contract.ts。
import type { Evidence } from "../contract.ts";
import { KNOWN } from "../scenes.ts";

const pick = (id: string): Evidence => KNOWN[id]!; // 13 個編號都在
export const EVIDENCE: Record<string, Evidence> = {
  A01: pick("FE-01"), A02: pick("FE-06"), A03: pick("FE-05"), A04: pick("FE-08"), A05: pick("FE-09"), A06: pick("FE-13"), A07: pick("FE-11"),
  A08: pick("FE-03"), A09: pick("FE-12"), A10: pick("FE-07"), A11: pick("FE-04"), A12: pick("FE-10"), A13: pick("FE-02"),
};
