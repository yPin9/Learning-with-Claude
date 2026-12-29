// 把每個前端各自建置成 ES 模組。shared：React 留成裸名稱，執行時由 import map 決定；bundled：各自包一份。
import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";
import react from "@vitejs/plugin-react";
import { build } from "vite";

process.env.NODE_ENV = "production"; // 要在匯入 react 之前，才會讀到正式版
const SHARED = ["react", "react/jsx-runtime", "react-dom/client"];
const ROOT = path.join(import.meta.dirname, "fronts");
type Entries = Record<string, string>;

async function bundle(entries: Entries, out: string, external: string[]): Promise<void> {
  await build({
    root: ROOT, configFile: false, logLevel: "error", mode: "production", publicDir: false, plugins: [react()],
    define: { "process.env.NODE_ENV": '"production"' },
    build: { outDir: out, emptyOutDir: false, minify: "oxc", lib: { entry: entries, formats: ["es"] }, rolldownOptions: { external, output: { entryFileNames: "[name].js", chunkFileNames: "[name]-[hash].js", minify: true } } },
  });
}

/** React 只有 CommonJS，瀏覽器不能直接用：替每個入口寫一個轉手檔，把名字一個一個匯出。 */
export async function vendor(out: string): Promise<Entries> {
  const tmp = fs.mkdtempSync(path.join(import.meta.dirname, "my-vendor-")), entries: Entries = {};
  try {
    for (const id of SHARED) {
      const names = Object.keys((await import(id)) as object).filter((n) => /^[A-Za-z_]\w*$/.test(n) && n !== "default"), file = `${id.replaceAll("/", "-")}`;
      fs.writeFileSync(path.join(tmp, `${file}.js`), `import * as all from "${id}";\nexport const { ${names.join(", ")} } = all.default ?? all;\n`);
      entries[file] = path.join(tmp, `${file}.js`);
    }
    await bundle(entries, out, []);
    return Object.fromEntries(SHARED.map((id) => [id, `./${id.replaceAll("/", "-")}.js`]));
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
}

export async function front(name: "board" | "report", out: string, share: boolean): Promise<void> {
  await bundle({ [name]: path.join(ROOT, `${name}.tsx`) }, out, share ? SHARED : []);
}

/** 對照組：一個 app 裝兩塊功能。 */
export async function single(out: string): Promise<void> {
  await bundle({ app: path.join(ROOT, "app.ts") }, out, []);
}

export function sizes(dir: string): { name: string; gzip: number }[] {
  const list = fs.readdirSync(dir).filter((f) => f.endsWith(".js")).map((name) => ({ name, gzip: gzipSync(fs.readFileSync(path.join(dir, name))).length }));
  if (!list.length) throw new Error(`${dir} 裡沒有 JavaScript`);
  return list.sort((a, b) => b.gzip - a.gzip);
}
