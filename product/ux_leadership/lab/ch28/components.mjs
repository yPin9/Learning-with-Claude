// 三個元件，都是「資料進、HTML 出」的純函式。無障礙寫在裡面，用的人不必記得。
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const need = (what, v) => { if (!v?.trim()) throw new Error(`${what} 不能沒有文字：報讀軟體會不知道它是什麼`); return esc(v); };

export function button({ label, kind = "secondary", type = "button", busy = false }) {
  if (!["primary", "secondary", "danger"].includes(kind)) throw new Error(`沒有 ${kind} 這種按鈕，可用 primary、secondary、danger`);
  // busy 用 aria-disabled 而不用 disabled，焦點才會留在按鈕上；擋住重複送出要由頁面的程式負責
  return `<button class="ds-button ds-button--${kind}" type="${type}"${busy ? ' aria-disabled="true"' : ""}>${need("按鈕", label)}${busy ? "中…" : ""}</button>`;
}

export function field({ id, label, hint, error, value = "", options }) {
  const about = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  const attrs = `id="${id}" name="${id}"${about ? ` aria-describedby="${about}"` : ""}${error ? ' aria-invalid="true"' : ""}`;
  const control = options
    ? `<select ${attrs}><option value="">請選擇</option>${options.map(([v, t]) => `<option value="${esc(v)}"${v === value ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`
    : `<input ${attrs} value="${esc(value)}">`;
  return `<div class="ds-field"><label for="${id}">${need(`欄位 ${id}`, label)}</label>${hint ? `<p class="ds-hint" id="${id}-hint">${esc(hint)}</p>` : ""}${control}${error ? `<p class="ds-error" id="${id}-error">${esc(error)}</p>` : ""}</div>`;
}
