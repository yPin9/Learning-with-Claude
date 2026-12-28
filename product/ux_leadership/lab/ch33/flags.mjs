// 最小的 flag 引擎：分桶、放量、互斥層、方案權限、關閉開關、預設值。純函式，曝光由呼叫的人在真的顯示時才記。
import crypto from "node:crypto";

// 同一把鹽＋同一個單位 → 永遠同一個 0 到 1 之間的數字。取 SHA-256 的前 4 個位元組除以 2^32。
export const bucket = (salt, unit) => crypto.createHash("sha256").update(`${salt}:${unit}`).digest().readUInt32BE(0) / 2 ** 32;

// ctx：{ user, tenant, plan }。回傳值與理由；理由寫進紀錄，查問題時才知道為什麼是這一版。
export function evaluate(flag, ctx) {
  const out = (value, reason) => ({ value, reason });
  if (!flag) return out("off", "沒有這個 flag");
  if (flag.killed) return out(flag.off, "已關閉");
  if (flag.kind === "ops") return out(flag.on, "營運開關");
  if (flag.kind === "permission") return flag.plans.includes(ctx.plan) ? out(flag.on, "方案包含") : out(flag.off, "方案不包含");
  if (flag.allow?.includes(ctx.tenant)) return out(flag.on, "指定名單");
  const unit = ctx[flag.unit];
  if (!unit) return out(flag.off, `缺少 ${flag.unit}`);
  if (flag.kind === "experiment") {
    const [from, to] = flag.slice, at = bucket(flag.layer, unit); // 先問：在這一層的哪一段？
    if (at < from || at >= to) return out(flag.off, "同一層的別人在用");
    return bucket(flag.salt, unit) < flag.split ? out(flag.on, "實驗組") : out(flag.off, "對照組"); // 再用自己的鹽分兩組
  }
  return bucket(flag.salt, unit) < flag.rollout ? out(flag.on, `放量 ${flag.rollout * 100}%`) : out(flag.off, `放量 ${flag.rollout * 100}%`);
}
