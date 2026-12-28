// 分桶器的性質：穩定、均勻、放量只增不減、互斥層不重疊。
import { spawnSync } from "node:child_process";
import { bucket, evaluate } from "./flags.mjs";

const USERS = Array.from({ length: 32000 }, (_, i) => `U${String(i + 1).padStart(5, "0")}`);
const TENANTS = Array.from({ length: 400 }, (_, i) => `T${String(i + 1).padStart(3, "0")}`);
const pct = (x) => `${(100 * x).toFixed(1)}%`;

console.log("[穩定] 同一個人，算幾次、在哪個程式算都一樣");
const py = spawnSync("uv", ["run", "--quiet", "python", "-c", `
import hashlib
for u in ("U00001","U00002","U00003"): print(int.from_bytes(hashlib.sha256(f"booking-form-v2:{u}".encode()).digest()[:4],"big")/2**32)`], { encoding: "utf8" }).stdout.trim().split("\n").map(Number);
["U00001", "U00002", "U00003"].forEach((u, i) => console.log(`  ${u}  Node ${bucket("booking-form-v2", u).toFixed(6)}  Python ${py[i].toFixed(6)}`));

console.log("[均勻] 32,000 人分成 10 格，每格期望 3,200");
const cells = Array(10).fill(0);
for (const u of USERS) cells[Math.floor(bucket("booking-form-v2", u) * 10)]++;
const chi = cells.reduce((s, n) => s + (n - 3200) ** 2 / 3200, 0);
console.log(`  ${cells.join(" ")}  卡方 ${chi.toFixed(1)}（自由度 9，超過 16.9 才可疑）`);

console.log("[放量] 1% → 10% → 50%，已經看到新版的人會不會被換回去");
const at = (r) => new Set(USERS.filter((u) => evaluate({ kind: "release", unit: "user", salt: "booking-form-v2", rollout: r, on: 1, off: 0 }, { user: u }).value));
const [a, b, c] = [0.01, 0.1, 0.5].map(at);
console.log(`  人數 ${a.size} → ${b.size} → ${c.size}；被換回舊版的 ${[...a].filter((u) => !b.has(u)).length + [...b].filter((u) => !c.has(u)).length} 人`);
console.log(`  如果每次載入都重新擲骰子：放量 50% 時，開五次頁面的人有 ${pct(1 - 2 * 0.5 ** 5)} 會看到兩種版本`);

console.log("[改用租戶當單位] 400 家：40 家大客戶各 440 人，其餘各 40 人（假設）");
const size = (t) => (Number(t.slice(1)) <= 40 ? 440 : 40);
for (const r of [0.01, 0.1, 0.5]) { const on = TENANTS.filter((t) => bucket("booking-form-v2", t) < r); console.log(`  放量 ${pct(r)}：${on.length} 家，占使用者 ${pct(on.reduce((s, t) => s + size(t), 0) / 32000)}`); }

console.log("[互斥層] 兩個實驗都會改訂房頁，各拿一半的人");
const E1 = { kind: "experiment", unit: "user", layer: "layer-booking", slice: [0, 0.5], split: 0.5, salt: "exp-capacity-hint", on: "on", off: "off" };
const E2 = { ...E1, slice: [0.5, 1], salt: "exp-date-example" };
const E3 = { ...E1, layer: "layer-mine", slice: [0, 1], salt: "exp-undo-wording" }; // 另一層：我的預約
const inside = (f, u) => evaluate(f, { user: u }).reason.endsWith("組"), on = (f, u) => evaluate(f, { user: u }).value === "on";
console.log(`  在實驗一 ${USERS.filter((u) => inside(E1, u)).length} 人、在實驗二 ${USERS.filter((u) => inside(E2, u)).length} 人、兩個都在 ${USERS.filter((u) => inside(E1, u) && inside(E2, u)).length} 人`);
const v = USERS.filter((u) => inside(E1, u) && on(E1, u)), k = USERS.filter((u) => inside(E1, u) && !on(E1, u));
console.log(`  另一層的實驗三，在實驗一的兩組裡各占 ${pct(v.filter((u) => on(E3, u)).length / v.length)} 與 ${pct(k.filter((u) => on(E3, u)).length / k.length)}`);

