// 看迷你打包器的輸出：node ch34/mini/cli.ts <目錄> <入口檔> <wrap|hoist>
import path from "node:path";
import { hoist, wrap } from "./emit.ts";
import { graph } from "./graph.ts";

const [dir = "ch34/page/src", entry = "main.ts", how = "hoist"] = process.argv.slice(2);
const order = graph(path.resolve(dir), entry);
console.log((how === "wrap" ? wrap(order) : hoist(order)).code);
