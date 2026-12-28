const list = document.querySelector("#list"), count = document.querySelector("#count");
let rooms = [], timer;
// 看得到畫面的人會發現卡片變少了；聽的人要有一句話。停手半秒才說，不然每按一鍵唸一次。
function announce(q) {
  clearTimeout(timer);
  timer = setTimeout(() => { const n = list.children.length; count.textContent = n ? `找到 ${n} 間會議室。` : `沒有名稱包含「${q}」的會議室。`; }, 500);
}
function render(q) {
  list.replaceChildren(...rooms.filter((r) => r.name.toLowerCase().includes(q.toLowerCase())).map((r) => {
    const card = document.createElement("div");
    card.className = "card";
    const img = document.createElement("img");
    img.src = `/img/${r.id}.svg?wait=600`;
    img.alt = ""; // 裝飾圖：名稱、人數、設備都在下面那行字裡
    const p = document.createElement("p");
    p.textContent = `${r.name}　${r.capacity} 人　${r.equipment.join("、") || "無設備"}`;
    card.append(img, p);
    return card;
  }));
}
document.querySelector("#q").addEventListener("input", (e) => {
  const end = performance.now() + 300; // 模擬每次按鍵都在主執行緒重算整份索引
  while (performance.now() < end);
  render(e.target.value);
  announce(e.target.value);
});
fetch("/api/rooms").then((r) => r.json()).then((r) => { rooms = r; render(""); });
setTimeout(() => {
  const b = document.createElement("div");
  b.className = "banner";
  b.textContent = "公告：12/24 下午 6 點後系統維護";
  document.querySelector("#notice").append(b);
}, 1200);
