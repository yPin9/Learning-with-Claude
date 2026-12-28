// 手動合併：ch30 的位移與卡頓修正＋ch32 的替代文字與狀態訊息。兩章都改了這個檔，不能用後面的蓋掉前面的。
const list = document.querySelector("#list"), q = document.querySelector("#q"), count = document.querySelector("#count");
let cards = [], index = null, timer;

function draw(r) {
  const card = document.createElement("div");
  card.className = "card";
  const img = document.createElement("img");
  img.width = 640; img.height = 240; // ch30：圖還沒到，瀏覽器就知道要留多高
  img.src = `/img/${r.id}.svg?wait=600`;
  img.alt = ""; // ch32：裝飾圖，名稱、人數、設備都在下面那行字裡
  const p = document.createElement("p");
  p.textContent = `${r.name}　${r.capacity} 人　${r.equipment.join("、") || "無設備"}`;
  card.append(img, p);
  return card;
}
// ch30：卡片只畫一次，搜尋時切換顯示。索引還沒好就先全部顯示。
function show() {
  const word = q.value.toLowerCase();
  cards.forEach((c, i) => { c.hidden = index !== null && !index[i].includes(word); });
}
// ch32：停手半秒才說結果。ch32 原本數 list.children，合併後卡片只是藏起來，要改數沒藏的。
function announce() {
  clearTimeout(timer);
  timer = setTimeout(() => {
    const n = cards.filter((c) => !c.hidden).length;
    count.textContent = n ? `找到 ${n} 間會議室。` : `沒有名稱包含「${q.value}」的會議室。`;
  }, 500);
}

const pause = () => globalThis.scheduler?.yield?.() ?? new Promise((r) => setTimeout(r)); // 讓瀏覽器先處理按鍵與畫面
async function buildIndex(rooms) { // ch30：同樣 300 ms 的工作，整頁只做一次，切成 30 段
  for (let i = 0; i < 30; i++) {
    const end = performance.now() + 10;
    while (performance.now() < end);
    await pause();
  }
  return rooms.map((r) => r.name.toLowerCase());
}

q.addEventListener("input", () => { show(); announce(); });
fetch("/api/rooms").then((r) => r.json()).then(async (rooms) => {
  cards = rooms.map(draw);
  list.replaceChildren(...cards);
  index = await buildIndex(rooms);
  show(); // 建索引期間打的字，補篩一次
  if (q.value) announce(); // 補篩之後張數變了，要重說
});
setTimeout(() => {
  const b = document.createElement("div");
  b.className = "banner";
  b.textContent = "公告：12/24 下午 6 點後系統維護";
  document.querySelector("#notice").append(b);
}, 1200);
