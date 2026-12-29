// 和 app/public/book.js 相同，只多了「送出中」與「連線中斷」兩種狀態（UX-02）。其他問題刻意保留。
const $ = (s) => document.querySelector(s);
const form = $("#f"), room = $("#room"), msg = $("#msg"), submit = $("#submit");
msg.setAttribute("role", "status"); // 內容改變時，報讀軟體會唸出來

room.addEventListener("click", (e) => {
  const li = e.target.closest("li");
  if (li) { room.dataset.value = li.dataset.v; room.querySelector("span").textContent = li.textContent; }
  room.classList.toggle("open");
});

function wipe() {
  form.reset();
  room.dataset.value = "";
  room.querySelector("span").textContent = "選擇空間";
}
$("#clear").addEventListener("click", wipe);

let sending = false;
function setSending(on) {
  sending = on;
  submit.setAttribute("aria-disabled", String(on)); // 不用 disabled，避免鍵盤焦點突然消失
  submit.textContent = on ? "送出中…" : "送出";
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (sending) return;
  const v = Object.fromEntries(new FormData(form));
  const required = ["title", "date", "start", "end", "attendees", "dept", "ext", "cost", "purpose"];
  if (!room.dataset.value || required.some((k) => !v[k]) || !/^\d{4}\/\d{2}\/\d{2}$/.test(v.date)) {
    msg.textContent = "E-4012 驗證失敗";
    wipe();
    return;
  }
  setSending(true);
  msg.textContent = "正在訂會議室…";
  try {
    const res = await fetch("/api/bookings", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ ...v, room: room.dataset.value, date: v.date.replaceAll("/", "-"), owner: "alice" }),
    });
    const body = await res.json();
    msg.textContent = res.ok ? "作業完成" : `${body.code} 作業失敗`;
    wipe();
  } catch {
    msg.textContent = "連線中斷，不確定有沒有訂到。請先到「個人單據」確認，再決定要不要重送。";
  } finally {
    setSending(false);
  }
});
