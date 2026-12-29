const $ = (s) => document.querySelector(s);
const form = $("#f"), msg = $("#msg");

function wipe() {
  form.reset(); // 會議室現在是表單裡的欄位，跟著一起清
}
$("#clear").addEventListener("click", wipe);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const v = Object.fromEntries(new FormData(form));
  const required = ["room", "title", "date", "start", "end", "attendees", "dept", "ext", "cost", "purpose"];
  if (required.some((k) => !v[k]) || !/^\d{4}\/\d{2}\/\d{2}$/.test(v.date)) {
    msg.textContent = "E-4012 驗證失敗";
    wipe();
    return;
  }
  const res = await fetch("/api/bookings", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...v, date: v.date.replaceAll("/", "-"), owner: "alice" }),
  });
  const body = await res.json();
  msg.textContent = res.ok ? "作業完成" : `${body.code} 作業失敗`;
  wipe();
});
