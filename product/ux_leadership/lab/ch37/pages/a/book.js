// 課程作者手寫的示範，不是任何模型的實際輸出。
const form = document.querySelector("#f"), msg = document.querySelector("#msg");
document.querySelector("#submit").addEventListener("click", async () => {
  const data = Object.fromEntries(new FormData(form));
  const res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  form.reset();
  msg.textContent = res.ok ? "預約成功！" : "哎呀，出了點狀況，請再試一次。";
});
