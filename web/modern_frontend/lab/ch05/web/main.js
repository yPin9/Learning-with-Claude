import { renderRow } from "./board.js?wait=200";

document.querySelector("#list").innerHTML = [renderRow("Taipei", "09:00"), renderRow("Tokyo", "15:00")].join("");
document.querySelector("#report").addEventListener("click", async () => {
  const { report } = await import("./report.js"); // 按了才下載
  document.querySelector("#report").textContent = report();
});
