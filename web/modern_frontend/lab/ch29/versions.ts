import type { Plugin } from "vite";

export const BEFORE = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app"];
export const PLAIN = [...BEFORE, "ch29/app", "ch29/plain"];
export const APP = [...BEFORE, "ch29/app"];

/** 打包時在每個元件開頭加一行，讓測試能指定哪一個壞掉。找不到位置就停下來。 */
export function breakable(names: string[]): Plugin {
  const seen = new Set<string>();
  return {
    name: "breakable", enforce: "pre",
    transform(code, id) {
      const name = names.find((n) => id.endsWith(`/app/src/${n === "BoardProvider" ? "BoardContext" : n}.tsx`));
      if (!name) return;
      const start = new RegExp(`function ${name}\\(.*\\) \\{\\n`);
      if (!start.test(code)) throw new Error(`${name} 的寫法變了，放不進故障`);
      seen.add(name);
      return code.replace(start, (line) => `${line}  if (globalThis.__break === "${name}") throw new Error("故意弄壞 ${name}");\n`);
    },
    buildEnd(error) { if (!error && seen.size !== names.length) throw new Error("有元件沒有打包進來"); },
  };
}
