// 邊界寫法各畫一格，讓 compare.ts 比對迷你版與真的 React。
import { createRoot } from "../mini/react.ts";

const zero = 0, off = false, link = "javascript:alert(1)";
const cases = {
  "{0 && <b />}": <i>{zero && <b />}</i>,
  "{false}{null}": <i>{off}{null}</i>,
  "disabled={false}": <input disabled={off} />,
  "disabled={true}": <input disabled={true} />,
  "aria-hidden={false}": <i aria-hidden={off} />,
  "width: 10": <i style={{ width: 10 }} />,
  "javascript: 連結": <a href={link}>x</a>, // oxlint-disable-line no-script-url
  "<svg>": <svg><path d="M0 0h9" /></svg>,
};

export function showCases(container: HTMLElement): void {
  createRoot(container).render(Object.entries(cases).map(([name, element]) => <section key={name} data-case={name}>{element}</section>));
}
