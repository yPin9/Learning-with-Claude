// 頁面上的收集器。只收允許清單裡的欄位；離開頁面時用 sendBeacon 一次送出。
import { onCLS, onINP, onLCP } from "/web-vitals.js";
const ALLOW = { page_open: [], field_error: ["field", "rule"], submit: [], submit_ok: [], submit_fail: ["rule"], js_error: ["where"], vital: ["name", "rating", "value"] };
const queue = [], form = document.documentElement.dataset.form, page = location.pathname; // 不收網址的查詢字串
export function ux(type, detail = {}) {
  if (!(type in ALLOW)) return;
  const e = { type, page, form };
  for (const k of ALLOW[type]) if (detail[k] !== undefined) e[k] = detail[k];
  queue.push(e);
}
window.ux = ux; // 頁面程式用這個送事件
for (const on of [onCLS, onINP, onLCP]) on((m) => ux("vital", { name: m.name, rating: m.rating, value: Math.round(m.value * 1000) / 1000 }));
addEventListener("error", (e) => ux("js_error", { where: `${new URL(e.filename || location.href).pathname}:${e.lineno}` })); // 不收錯誤訊息，裡面可能有使用者輸入
ux("page_open");
addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden" && queue.length) navigator.sendBeacon("/rum", JSON.stringify(queue.splice(0))); });
