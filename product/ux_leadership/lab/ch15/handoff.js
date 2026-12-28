// 人工接手：把 AI 已經看懂的部分帶進原本的訂房表單，焦點停在第一個還沒填的欄位。
// 網址例：/book.html?ask=原句&why=說明&room=tokyo&date=2026-12-09　沒有 ask 就什麼都不做。
const q = new URLSearchParams(location.search), form = document.querySelector("#f");
if (q.has("ask")) {
  for (const name of ["room", "title", "date", "start", "end"]) {
    const field = form.elements[name];
    if (!q.get(name)) continue;
    field.value = q.get(name);
    field.dispatchEvent(new Event("change", { bubbles: true })); // 走和手動輸入一樣的檢查，下方會說出系統的理解
  }
  const note = document.createElement("p");
  note.id = "handoff"; note.setAttribute("role", "status");
  note.textContent = `${q.get("why")}還沒有訂任何會議室。看得懂的部分已經填好，請檢查並補完。你剛才說的是：「${q.get("ask")}」`;
  form.before(note);
  [...form.elements].find((e) => e.name && !e.value)?.focus();
}
