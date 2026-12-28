const $ = (s) => document.querySelector(s);
const form = $("#f"), room = $("#room"), msg = $("#msg");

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

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const v = Object.fromEntries(new FormData(form));
  const required = ["title", "date", "start", "end", "attendees", "dept", "ext", "cost", "purpose"];
  if (!room.dataset.value || required.some((k) => !v[k]) || !/^\d{4}\/\d{2}\/\d{2}$/.test(v.date)) {
    msg.textContent = "E-4012 驗證失敗";
    wipe();
    return;
  }
  const res = await fetch("/api/bookings", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...v, room: room.dataset.value, date: v.date.replaceAll("/", "-"), owner: "alice" }),
  });
  const body = await res.json();
  msg.textContent = res.ok ? "作業完成" : `${body.code} 作業失敗`;
  wipe();
});
