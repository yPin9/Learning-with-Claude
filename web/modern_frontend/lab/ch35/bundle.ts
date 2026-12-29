// 把幾段程式當成檔案，直接打包。小實驗不必在硬碟上放一堆檔案，用的就是上一章的虛擬模組。
import { build, type InlineConfig, type Plugin, type Rolldown } from "vite";

export type Files = Record<string, string>;
export type Result = { code: string; chunks: Rolldown.OutputChunk[]; warnings: string[] };
const PREFIX = "/lab/";

/** files 的鍵是檔名，入口固定是 main.js。sideEffects 列出「package.json 會標成沒有副作用」的檔案。 */
export async function bundle(files: Files, opts: { minify?: boolean; pure?: string[]; config?: InlineConfig } = {}): Promise<Result> {
  const warnings: string[] = [], warn = (m: string) => { warnings.push(m); };
  const memory: Plugin = {
    name: "memory", enforce: "pre",
    resolveId(id, from) {
      if (id === "main.js") return PREFIX + id;
      if (!id.startsWith("./") || !from?.startsWith(PREFIX)) return null;
      const name = id.slice(2);
      if (!(name in files)) throw new Error(`沒有 ${name} 這個檔`);
      return { id: PREFIX + name, moduleSideEffects: opts.pure?.includes(name) ? false : null };
    },
    load(id) { return id.startsWith(PREFIX) ? files[id.slice(PREFIX.length)] ?? null : null; },
  };
  const before = process.env.NODE_ENV;
  process.env.NODE_ENV = "production";
  const { build: b, ...rest } = opts.config ?? {};
  const out = await build({
    configFile: false, logLevel: "warn", ...rest, plugins: [memory, rest.plugins ?? []],
    customLogger: { info() {}, warn, warnOnce: warn, error: warn, clearScreen() {}, hasErrorLogged: () => false, hasWarned: false },
    build: { write: false, minify: opts.minify === false ? false : "oxc", modulePreload: { polyfill: false }, rolldownOptions: { input: "main.js", preserveEntrySignatures: false, experimental: { attachDebugInfo: "none" } }, ...b },
  }).finally(() => { if (before === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = before; });
  if (Array.isArray(out) || !("output" in out)) throw new Error("沒有得到打包結果");
  const chunks = out.output.filter((o) => o.type === "chunk");
  if (!chunks.length) throw new Error("打包後沒有任何程式檔");
  return { code: chunks.map((c) => c.code).join("\n"), chunks, warnings };
}
