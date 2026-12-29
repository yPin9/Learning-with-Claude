// 型別計算要花多少力氣？用 tsc --extendedDiagnostics 數實例化次數與型別個數。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { tsc } from "../ch06/lens.ts";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "fe09-"));
fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ extends: path.resolve(import.meta.dirname, "../tsconfig.base.json"), compilerOptions: { types: [] }, files: ["t.ts"] }));

function measure(source: string): { instantiations: number; types: number; error: string } {
  fs.writeFileSync(path.join(dir, "t.ts"), `${source}\nexport {};\n`);
  const { output, errors } = tsc(dir, ["--extendedDiagnostics"]);
  const read = (name: string): number => {
    const m = new RegExp(`^${name}:\\s+([\\d,]+)`, "m").exec(output);
    if (!m) throw new Error(`診斷輸出裡沒有 ${name}`);
    return Number(m[1]!.replaceAll(",", ""));
  };
  return { instantiations: read("Instantiations"), types: read("Types"), error: errors[0] ? errors[0].text.split("error ")[1]!.split("\n")[0]! : "" };
}

const RECURSION = {
  逐字拆開: 'type Chars<S extends string> = S extends `${infer H}${infer R}` ? [H, ...Chars<R>] : [];',
  帶累加器: 'type Chars<S extends string, Acc extends string[] = []> = S extends `${infer H}${infer R}` ? Chars<R, [...Acc, H]> : Acc;',
};
const DIGIT = "0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9";
const CLOCK = `type D = ${DIGIT}; type H = \`\${0 | 1}\${D}\` | \`2\${0 | 1 | 2 | 3}\`; type M = \`\${0 | 1 | 2 | 3 | 4 | 5}\${D}\`;`;
const PRODUCT: [string, string][] = [
  ["半小時一格", 'type T = `${H}:${"00" | "30"}`;'],
  ["時:分", "type T = `${H}:${M}`;"],
  ["時:分:秒", "type T = `${H}:${M}:${M}`;"],
  ["時:分-時:分", "type T = `${H}:${M}-${H}:${M}`;"],
];

try {
  const base = measure("");
  const show = (name: string, m: ReturnType<typeof measure>): void => console.log(`${name}  實例化 ${m.instantiations - base.instantiations}，新型別 ${m.types - base.types}${m.error ? `\n    ${m.error}` : ""}`);
  for (const [name, code] of Object.entries(RECURSION)) for (const n of [10, 40, 60, 400, 900, 1100]) {
    const m = measure(`${code}\ntype X = Chars<"${"a".repeat(n)}">;\nexport const size: X["length"] = ${n};`);
    show(`${name} ${n} 字`, m);
    if (m.error) break;
  }
  for (const [name, code] of PRODUCT) show(name, measure(`${CLOCK}\n${code}\nexport const t = "" as T;`));
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
