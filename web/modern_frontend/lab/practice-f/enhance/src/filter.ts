// 瀏覽器端全部的程式：HTML 已經有每一間，這裡只決定哪幾間要藏起來。
import "../../style.css";
import { countText, fits, parsePeople, remember } from "../../hydrate/public.ts";

const box = document.querySelector<HTMLInputElement>("#people"), status = document.querySelector("output");
const cards = [...document.querySelectorAll<HTMLElement>("[data-room]")];

function apply(input: HTMLInputElement): void {
  const people = parsePeople(input.value);
  for (const c of cards) c.hidden = !fits(Number(c.dataset.capacity), people);
  if (status) status.textContent = countText(cards.filter((c) => !c.hidden).length);
  remember(people);
}
if (box) {
  box.addEventListener("input", () => apply(box));
  if (box.value !== box.defaultValue) apply(box); // 程式到達之前就打好的字
}
