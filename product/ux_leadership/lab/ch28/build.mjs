// 把 tokens/*.tokens.json 轉成 CSS 變數：亮色放 :root，暗色只輸出會變的語意層。用法：node ch28/build.mjs 輸出目錄
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import StyleDictionary from "style-dictionary";

const HERE = import.meta.dirname;
export async function buildTokens(outDir, tokenDir = path.join(HERE, "tokens")) {
  const src = (...n) => n.map((x) => path.join(tokenDir, `${x}.tokens.json`));
  const css = (source, destination, selector, filter) => new StyleDictionary({
    source, log: { verbosity: "silent" },
    platforms: { css: { transformGroup: "css", buildPath: outDir + path.sep, files: [{ destination, format: "css/variables", filter, options: { selector, outputReferences: true, showFileHeader: false } }] } },
  }).buildAllPlatforms();
  await css(src("primitive", "semantic.light", "component"), "light.css", ":root");
  await css(src("primitive", "semantic.dark"), "dark.css", ':root[data-theme="dark"]', (t) => t.path[0] === "color");
  const out = path.join(outDir, "tokens.css");
  fs.writeFileSync(out, ["light.css", "dark.css"].map((f) => fs.readFileSync(path.join(outDir, f), "utf8")).join("\n"));
  for (const f of ["light.css", "dark.css"]) fs.rmSync(path.join(outDir, f));
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) console.log(fs.readFileSync(await buildTokens(process.argv[2]), "utf8"));
