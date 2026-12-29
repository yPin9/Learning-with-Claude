// 看 JSX 變成什麼、元素是什麼。不開瀏覽器：元素是普通物件，和 DOM 無關。
import { transformWithOxc } from "vite";
import { isElement, jsx, type Props } from "./mini/react.ts";

const source = `export const view = (
  <div className="block" data-id={6}>
    供應商來訪
    {bookedFor && <small>（{bookedFor}）</small>}
    <Badge key="mine" text="我訂的" />
  </div>
);`;
const { code } = await transformWithOxc(source, "view.tsx", { jsx: { runtime: "automatic", importSource: "/mini" } });
console.log("[Oxc 的輸出]\n" + code.trim());

const Badge = ({ text }: Props) => jsx("em", { children: text as string });
const view = jsx("div", { className: "block", children: ["供應商來訪", jsx(Badge, { text: "我訂的" }, "mine")] });
console.log("\n[元素]");
console.dir(view, { depth: 5 });

const copy: unknown = JSON.parse(JSON.stringify(view));
console.log("\n[經過 JSON 一趟]");
console.dir(copy, { depth: 5 });
console.log(`原本的是元素：${isElement(view)}；繞過 JSON 的是元素：${isElement(copy)}`);
