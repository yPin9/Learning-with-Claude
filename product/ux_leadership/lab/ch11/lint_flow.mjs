// 讀流程 JSON，找出死路、走不到的狀態與沒接的後端結果。用法：node ch11/lint_flow.mjs ch11/flows/old.json
// on＝畫面有告訴使用者的路；workaround＝使用者自己想出來的路（不算出口）。
import fs from "node:fs";

const OUTCOMES = ["201", "400", "409", "斷線"]; // 對 POST /api/bookings，使用者可能遇到的四種結果

export function distances(states, from) { // 只沿著 on 走，算到每個狀態要幾步
  const d = new Map([[from, 0]]);
  for (const s of d.keys()) for (const t of Object.values(states[s].on)) if (!d.has(t)) d.set(t, d.get(s) + 1);
  return d;
}

export function lint({ start, states }) {
  const bad = [];
  const known = Object.fromEntries(Object.entries(states).map(([s, v]) => [s, { ...v, on: Object.fromEntries(Object.entries(v.on).filter(([, t]) => states[t])) }]));
  const goals = Object.keys(states).filter((s) => states[s].kind === "goal");
  const seen = distances(known, start);
  for (const [s, v] of Object.entries(states)) {
    for (const [ev, t] of Object.entries(v.on)) if (!states[t]) bad.push(["指向不存在", `${s}：「${ev}」→ ${t}`]);
    if (!seen.has(s)) bad.push(["走不到", s]);
    if (v.kind === "goal") continue;
    const hack = Object.keys(v.workaround ?? {});
    if (!Object.keys(v.on).length) bad.push(["死路", s + (hack.length ? `（使用者只能：${hack.join("、")}）` : "（什麼都沒寫）")]);
    else if (!goals.some((g) => distances(known, s).has(g))) bad.push(["到不了目標", s]);
    if (v.kind === "wait") for (const o of OUTCOMES) if (!v.on[o]) bad.push(["結果沒接", `${s}：後端回 ${o} 時要去哪裡？`]);
  }
  return bad;
}

export function recovery({ states }) { // 每個錯誤狀態回到目標最少要幾步
  const goals = Object.keys(states).filter((s) => states[s].kind === "goal");
  return Object.keys(states).filter((s) => states[s].kind === "error").map((s) => {
    const d = distances(states, s);
    const n = Math.min(...goals.map((g) => d.get(g) ?? Infinity));
    return [s, n];
  });
}

if (import.meta.main) {
  let total = 0;
  for (const f of process.argv.slice(2)) {
    const flow = JSON.parse(fs.readFileSync(f, "utf8"));
    const kinds = Object.values(flow.states).map((s) => s.kind);
    const bad = lint(flow);
    total += bad.length;
    console.log(`${flow.name}\n  ${kinds.length} 個狀態，其中錯誤 ${kinds.filter((k) => k === "error").length} 個；問題 ${bad.length} 個`);
    for (const [k, m] of bad) console.log(`  ✗ ${k}  ${m}`);
    if (!bad.length) for (const [s, n] of recovery(flow)) console.log(`  ${s}：照畫面走，${n} 步訂到`);
  }
  process.exitCode = total ? 1 : 0;
}
