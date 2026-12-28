// 檢查 lab 需要的東西在不在，並真的開一次瀏覽器。
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import fs from "node:fs";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const require = createRequire(import.meta.url);
const pkg = (n) => JSON.parse(fs.readFileSync(new URL(`../node_modules/${n}/package.json`, import.meta.url))).version;
const say = (name, got) => console.log(`${name.padEnd(18)}${got}`);

say("node", process.version);
for (const n of ["playwright", "axe-core", "lighthouse", "web-vitals", "style-dictionary"]) say(n, pkg(n));
say("python", execFileSync("uv", ["run", "--quiet", "python", "-c", "import sys,numpy,scipy;print(sys.version.split()[0],'numpy',numpy.__version__,'scipy',scipy.__version__)"], { encoding: "utf8" }).trim());

const srv = await start({ latency: 0 });
const browser = await chromium.launch();
say("chromium", browser.version());
const page = await browser.newPage();
await page.goto(srv.url + "/book.html");
say("book.html 標題", await page.textContent("h1"));
await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
const r = await page.evaluate(() => axe.run());
say("axe 違規規則", r.violations.map((v) => `${v.id}(${v.nodes.length})`).join(" "));
await browser.close();
await srv.close();
