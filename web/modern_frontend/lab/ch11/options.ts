// 同一個檔案，設定一行一行加上去，看每一行多抓到什麼。
import { tsc } from "./run-tsc.ts";

const BASE = ["--ignoreConfig", "--noEmit", "--module", "esnext", "--moduleResolution", "bundler", "--allowImportingTsExtensions", "--types", "node"];
const LEVELS: [string, string[]][] = [
  ["6.0 以前的預設", ["--strict", "false", "--noUncheckedSideEffectImports", "false"]],
  ["7.1 的預設", []],
  ["＋noUncheckedIndexedAccess", ["--noUncheckedIndexedAccess"]],
  ["＋exactOptionalPropertyTypes", ["--exactOptionalPropertyTypes"]],
  ["＋noImplicitReturns", ["--noImplicitReturns"]],
];
const args = [...BASE], seen = new Set<string>();
for (const [name, more] of LEVELS) {
  const run = [...args, ...more, "strict/loose.ts"];
  if (!name.startsWith("6.0")) args.push(...more);
  const { errors } = tsc(".", run);
  console.log(`${name}：${errors.length} 個錯誤`);
  for (const e of errors) if (!seen.has(e)) { seen.add(e); console.log(`  ${e}`); }
}
if (seen.size < 5) throw new Error("抓到的比預期少，設定可能沒有生效");
