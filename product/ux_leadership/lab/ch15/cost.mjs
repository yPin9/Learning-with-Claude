// 提案制和自動執行，哪一種比較便宜？單位是「人・分鐘」，每 100 筆請求。所有參數都是假設，改了再跑。
const P = {
  error: 0.02,     // AI 弄錯、後端規則又擋不下的比例
  review: 10 / 60, // 看提案並按確認
  glance: 3 / 60,  // 看一眼「已經幫你訂好」
  caught: 0.6,     // 提案錯了，確認時看出來的比例
  noticed: 0.3,    // 自動執行錯了，看通知時發現的比例
  fix: 1,          // 發現之後改好
};
const proposal = (p, loss) => 100 * (p.review + p.error * (p.caught * p.fix + (1 - p.caught) * loss));
const auto = (p, loss) => 100 * (p.glance + p.error * (p.noticed * p.fix + (1 - p.noticed) * loss));
// 兩者相等時，一次沒被發現的錯要值多少人・分鐘
const even = (p) => { const gap = p.caught - p.noticed; return gap <= 0 ? Infinity : p.fix + (p.review - p.glance) / p.error / gap; };
const f = (x) => (x === Infinity ? "提案永遠不划算" : `${x.toFixed(0)} 人・分鐘`);

console.log("[每 100 筆的代價] 單位：人・分鐘");
for (const [what, loss] of [["內部兩人討論，走錯房間換一間（10）", 10], ["六個人陪客戶站在走廊十分鐘（60）", 60], ["十二人的會，改期一次（240）", 240]]) {
  const [a, b] = [proposal(P, loss), auto(P, loss)];
  console.log(`  提案 ${a.toFixed(0).padStart(3)}　自動 ${b.toFixed(0).padStart(3)}　${a < b ? "提案" : "自動"}較便宜　${what}`);
}
console.log(`[打平點] 一次沒發現的錯代價超過 ${f(even(P))}，就該用提案`);
console.log("[把假設各動一個，打平點變成]");
const rows = [["AI 錯誤率 2% → 10%", { error: 0.1 }], ["AI 錯誤率 2% → 0.5%", { error: 0.005 }], ["看提案 10 秒 → 25 秒", { review: 25 / 60 }], ["確認時看得出錯 60% → 90%", { caught: 0.9 }], ["確認時看得出錯 60% → 35%", { caught: 0.35 }], ["確認時看得出錯 60% → 30%（和自動一樣）", { caught: 0.3 }]];
for (const [what, change] of rows) console.log(`  ${what}：${f(even({ ...P, ...change }))}`);
