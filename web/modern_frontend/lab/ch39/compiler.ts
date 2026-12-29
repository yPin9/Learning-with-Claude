// 把 React Compiler 接進 tools/build.ts，並數元件函式被呼叫幾次。
import babel from "@rolldown/plugin-babel";
import { reactCompilerPreset } from "@vitejs/plugin-react";
import type { Plugin, PluginOption } from "vite";

/** 官方的接法：react() 之外再加 Babel，只用編譯器這一個 preset。 */
export const compiler = (options: Parameters<typeof reactCompilerPreset>[0] = {}): PluginOption => babel({ presets: [reactCompilerPreset(options)] });

/** 只編譯名單上的檔案。改的是 Rolldown 的過濾條件，其他檔案連 Babel 都不會進。 */
export function compilerFor(files: RegExp[]): PluginOption {
  const preset = reactCompilerPreset();
  preset.rolldown = { ...preset.rolldown, filter: { ...preset.rolldown?.filter, id: { include: files } } };
  return babel({ presets: [preset] });
}

export type Ran = Record<string, number>;
declare global { var __ran: Ran | undefined }
/**
 * 在函式的第一行加計數，而且排在編譯器**之後**。
 * 寫在原始碼裡的 probe("Row") 會被編譯器當成計算的一部分收進快取，數到的是「快取沒中」，不是「執行」。
 */
export const countRuns = (names: string[]): Plugin => ({
  name: "count-runs",
  transform(code, id) {
    if (!/\/src\/[^/]+\.tsx$/.test(id)) return;
    const head = new RegExp(`function (${names.join("|")})\\([^\\n]*\\{\\n`, "g");
    if (!head.test(code)) return;
    return code.replace(head, (line, name: string) => `${line}  if (globalThis.__ran) globalThis.__ran.${name} = (globalThis.__ran.${name} ?? 0) + 1;\n`);
  },
});

/** ch39/src/Fail.tsx 專用：依 id 分開數。 */
export const countChildren: Plugin = {
  name: "count-children",
  transform(code, id) {
    if (!id.endsWith("/src/Fail.tsx")) return;
    const spot = /function (Child|Reader)\([^\n]*\{\n/g;
    if ((code.match(spot) ?? []).length !== 2) throw new Error("Fail.tsx 的寫法變了，計數放不進去");
    return code.replace(spot, (line) => `${line}  { const id = arguments[0].id; (globalThis.__ran ??= {})[id] = (globalThis.__ran[id] ?? 0) + 1; }\n`);
  },
};
