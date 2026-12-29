// 只換會議室這一欄。它是表單裡一個有 name 的原生欄位，新舊兩邊靠表單溝通，誰都不碰對方的節點。
import { createRoot } from "react-dom/client";

createRoot(document.getElementById("room-island")!).render(
  <select id="room" name="room" aria-label="會議室" defaultValue="">
    <option value="">選擇空間</option>
    <option value="taipei">Taipei</option><option value="tokyo">Tokyo</option><option value="seoul">Seoul</option>
  </select>,
);
