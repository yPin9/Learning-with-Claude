import { mount as board } from "./board.tsx";
import { mount as report } from "./report.tsx";

export function start(): void {
  board(document.querySelector<HTMLElement>("#board")!); // 外殼的 HTML 固定有這兩個節點
  report(document.querySelector<HTMLElement>("#report")!);
}
