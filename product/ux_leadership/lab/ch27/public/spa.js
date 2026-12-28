// 同一個 SPA 兩種寫法。網址帶 fix=1 時補上瀏覽器換頁本來會做的四件事。
const FIX = new URLSearchParams(location.search).has("fix");
const view = document.querySelector("#view");
const VIEWS = {
  home: ["首頁", `<p>選一間會議室，或直接<a href="?v=book">訂會議室</a>。</p>`],
  rooms: ["會議室", `<p>Taipei 6 人、Tokyo 12 人、Seoul 4 人</p>`],
  book: ["訂會議室", `<label>主旨 <input name="title"></label> <label>日期 <input name="date"></label>`],
};
function show(v, moved) {
  const [name, html] = VIEWS[v];
  view.innerHTML = `<h1>${name}</h1>${html}`;
  if (!FIX) return;
  document.title = `${name}｜預約系統`;                 // 1. 分頁標題，報讀軟體與瀏覽紀錄都用它
  if (moved) {
    const h1 = view.querySelector("h1");
    h1.tabIndex = -1; h1.focus();                       // 2. 焦點移到新內容的標題，並捲到那裡
  }
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a");
  if (!a) return;
  e.preventDefault();
  const v = new URL(a.href).searchParams.get("v");
  if (FIX) history.pushState({ v }, "", `?v=${v}&fix=1`); // 3. 網址，讓返回鍵、重新整理、貼連結都能用
  show(v, true);
});
if (FIX) addEventListener("popstate", () => show(new URLSearchParams(location.search).get("v") ?? "home", true)); // 4. 返回鍵
show(new URLSearchParams(location.search).get("v") ?? "home", false);
