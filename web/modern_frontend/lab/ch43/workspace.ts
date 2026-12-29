// npm workspaces 實際裝一次，不連網：連結、幽靈相依、同一個套件兩個版本。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch43-ws-")));
const npm = (args: string[], cwd = root): string => {
  // 快取放在暫存目錄，不動使用者家目錄的 ~/.npm
  const r = spawnSync("npm", [...args, "--offline", "--no-audit", "--no-fund", "--ignore-scripts", "--cache", path.join(root, ".cache"), "--loglevel", "error"], { cwd, encoding: "utf8" });
  if (r.status !== 0) throw new Error(`npm ${args.join(" ")}\n${r.stdout}${r.stderr}`);
  return r.stdout.trim();
};
const edit = (file: string, change: (j: { dependencies?: Record<string, string> }) => void) => {
  const f = path.join(root, file), j = JSON.parse(fs.readFileSync(f, "utf8")) as { dependencies?: Record<string, string> };
  change(j);
  fs.writeFileSync(f, JSON.stringify(j, null, 2));
};
const run = (code: string): string => {
  const f = path.join(root, "packages/report/src/try.js");
  fs.writeFileSync(f, code);
  const r = spawnSync(process.execPath, [f], { encoding: "utf8" });
  return r.status === 0 ? r.stdout.trim() : (/^(?:\w*Error.*)$/m.exec(r.stderr)?.[0] ?? r.stderr).replaceAll(root, "").replace(/ imported from.*/, "");
};
const clean = () => { for (const d of ["node_modules", "packages/report/node_modules", "packages/board/node_modules", "package-lock.json"]) fs.rmSync(path.join(root, d), { recursive: true, force: true }); };
const copies = (): string[] => { // 工作區本身是連結，會走到同一個檔案兩次，用真實路徑去掉重複
  const all = fs.readdirSync(root, { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(path.join("node_modules", "clock", "package.json")));
  return [...new Set(all.map((f) => fs.realpathSync(path.join(root, f))))].sort()
    .map((f) => `${path.relative(root, path.dirname(f))}（${(JSON.parse(fs.readFileSync(f, "utf8")) as { version: string }).version}）`);
};

try {
  fs.cpSync(path.join(import.meta.dirname, "mono"), root, { recursive: true });
  // 做兩個版本的假外部套件 clock，打包成 .tgz，和從 registry 下載的檔案同一種格式。
  for (const v of ["1.0.0", "2.0.0"]) {
    const d = path.join(root, `vendor/clock-${v[0]}`);
    fs.mkdirSync(d, { recursive: true });
    fs.writeFileSync(path.join(d, "package.json"), JSON.stringify({ name: "clock", version: v, type: "module", exports: "./index.js" }));
    fs.writeFileSync(path.join(d, "index.js"), `export const version = "${v}";\n`);
    npm(["pack", "--pack-destination", path.join(root, "vendor")], d);
  }
  const clock = (v: string) => `file:../../vendor/clock-${v}.tgz`;

  npm(["install"]);
  const link = path.join(root, "node_modules/@bei/domain");
  console.log(`node_modules/@bei/domain 是${fs.lstatSync(link).isSymbolicLink() ? "連結" : "複本"}，指到 ${path.relative(root, fs.realpathSync(link))}`);

  edit("packages/board/package.json", (j) => { j.dependencies = { ...j.dependencies, clock: clock("1.0.0") }; });
  clean(); npm(["install"]);
  const ghost = 'import { version } from "clock"; console.log(`拿到 clock ${version}`);';
  console.log(`只有 board 宣告 clock，report 卻去匯入（預設安裝）：${run(ghost)}`);
  clean(); npm(["install", "--install-strategy=linked"]);
  console.log(`同一份程式，改用 --install-strategy=linked：${run(ghost)}`);

  edit("packages/report/package.json", (j) => { j.dependencies = { ...j.dependencies, clock: clock("2.0.0") }; });
  clean(); npm(["install"]);
  console.log(`兩個套件要不同版本：${copies().join("、")}`);
} finally { fs.rmSync(root, { recursive: true, force: true }); }
