// 多型的 as 會拖慢型別檢查嗎？同樣 200 個連結與按鈕，比實例化次數（可重現），不比時間。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { compose, LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";

const WAYS: Record<string, [string, (i: number) => string]> = {
  "直接寫 <a>、<button>": ["", (i) => (i % 2 ? `<a href="/${i}">x</a>` : `<button type="button">x</button>`)],
  "兩個元件，共用 class": [`import type { ComponentPropsWithRef } from "react";\nconst cls = "button";\nconst Link = (p: ComponentPropsWithRef<"a">) => <a className={cls} {...p} />;\nconst Button = (p: ComponentPropsWithRef<"button">) => <button type="button" className={cls} {...p} />;`, (i) => (i % 2 ? `<Link href="/${i}">x</Link>` : `<Button>x</Button>`)],
  "一個元件，多型 as": [fs.readFileSync(path.join(LAB, "ch20/as.tsx"), "utf8").split("export const uses")[0]!, (i) => (i % 2 ? `<Box as="a" href="/${i}">x</Box>` : `<Box as="button">x</Box>`)],
};
const { dir, cleanup } = compose("ch20");
const counts: number[] = [];
try {
  const run = (code: string) => {
    fs.rmSync(path.join(dir, "app"), { recursive: true, force: true });
    fs.mkdirSync(path.join(dir, "app"));
    fs.writeFileSync(path.join(dir, "app/uses.tsx"), code);
    fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ extends: path.join(LAB, "tsconfig.base.json"), include: ["app"] }));
    const r = spawnSync(process.execPath, [path.join(LAB, "node_modules/typescript/bin/tsc"), "-p", dir, "--extendedDiagnostics"], { encoding: "utf8" });
    const n = Number(/Instantiations:\s+(\d+)/.exec(r.stdout)?.[1]);
    if (r.status !== 0 || !n) throw new Error(r.stdout + r.stderr);
    return n;
  };
  for (const [label, [head, use]] of Object.entries(WAYS)) {
    const body = (n: number) => `${head}\nexport const uses = [\n${Array.from({ length: n }, (_, i) => `  ${use(i)},`).join("\n")}\n];\n`;
    const few = run(body(2)), many = run(body(202));
    counts.push(many - few);
    console.log(`${label}：每多用 200 次，型別實例化多 ${many - few} 次`);
  }
} finally { cleanup(); }
check("這個寫法的多型 as 沒有比直接寫標籤貴", counts[2]! < counts[0]!);
finish();
