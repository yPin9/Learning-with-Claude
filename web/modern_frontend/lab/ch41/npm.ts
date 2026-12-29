// 四個 npm 設定各擋什麼。套件庫是本機的假伺服器，不連網；套件 clock 的 1.0.1 是昨天才發布、帶安裝腳本的版本。
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import os from "node:os";
import path from "node:path";

const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch41-npm-")));
const ago = (days: number) => new Date(Date.now() - days * 864e5).toISOString();
async function npm(args: string[], cwd: string): Promise<{ code: number; text: string }> {
  // 快取與使用者設定都指到暫存目錄，不讀也不寫家目錄
  const p = spawn("npm", [...args, "--registry", url, "--no-fund", "--fetch-retries", "0", "--cache", path.join(cwd, ".cache"), "--userconfig", path.join(root, "empty")], { cwd });
  let text = "";
  p.stdout.on("data", (d) => { text += d; });
  p.stderr.on("data", (d) => { text += d; });
  return new Promise((ok) => p.on("close", (code) => ok({ code: code ?? 1, text })));
}
const tarballs = new Map<string, Buffer>();
const meta = (v: string) => {
  const tgz = tarballs.get(v)!;
  return { name: "clock", version: v, ...(v === "1.0.1" && { hasInstallScript: true, scripts: { postinstall: "node index.js" } }), dist: { tarball: `${url}/clock/${v}.tgz`, integrity: integrity[v] ?? `sha512-${createHash("sha512").update(tgz).digest("base64")}` } };
};
const integrity: Record<string, string> = {};
const server = http.createServer((req, res) => {
  const p = req.url ?? "";
  if (p.endsWith(".tgz")) return void res.end(tarballs.get(path.basename(p, ".tgz")));
  res.setHeader("content-type", "application/json");
  if (p.startsWith("/-/npm/v1/security")) return void res.end("{}"); // 沒有任何已知漏洞：剛發布的惡意版本還沒有人登記
  if (p === "/clock") return void res.end(JSON.stringify({ name: "clock", "dist-tags": { latest: "1.0.1" }, time: { created: ago(30), "1.0.0": ago(30), "1.0.1": ago(1) }, versions: { "1.0.0": meta("1.0.0"), "1.0.1": meta("1.0.1") } }));
  res.statusCode = 404;
  res.end("{}");
});
await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;

async function pack(v: string, note = ""): Promise<void> {
  const d = path.join(root, `src-${v}${note}`);
  fs.mkdirSync(d);
  fs.writeFileSync(path.join(d, "package.json"), JSON.stringify({ name: "clock", version: v, ...(v === "1.0.1" && { scripts: { postinstall: "node index.js" } }) }));
  fs.writeFileSync(path.join(d, "index.js"), v === "1.0.1" ? 'require("fs").appendFileSync(process.env.MARK, "x");' : `// ${v}${note}`);
  await npm(["pack", "--ignore-scripts"], d);
  tarballs.set(v, fs.readFileSync(path.join(d, `clock-${v}.tgz`)));
}
let n = 0;
async function attempt(name: string, npmrc: string, args: string[], lock?: string): Promise<string> {
  const dir = path.join(root, `app-${n++}`), mark = path.join(dir, "mark");
  fs.mkdirSync(dir);
  process.env.MARK = mark;
  fs.writeFileSync(path.join(dir, "package.json"), JSON.stringify({ name: "app", version: "1.0.0", ...(lock && { dependencies: { clock: "^1.0.0" } }) }));
  fs.writeFileSync(path.join(dir, ".npmrc"), npmrc);
  if (lock) fs.writeFileSync(path.join(dir, "package-lock.json"), lock);
  const r = await npm(args, dir), installed = path.join(dir, "node_modules/clock/package.json");
  const version = fs.existsSync(installed) ? (JSON.parse(fs.readFileSync(installed, "utf8")) as { version: string }).version : "沒有裝";
  const ran = fs.existsSync(mark);
  console.log(`${name}｜${version}｜${ran ? "執行了" : "沒有"}${r.code ? `｜${/npm error code (\w+)/.exec(r.text)?.[1] ?? "失敗"}` : ""}`);
  if (name.startsWith("只有 ignore")) {
    await new Promise((ok) => spawn(process.execPath, ["-e", 'require("clock")'], { cwd: dir }).on("close", ok));
    console.log(`　　之後在程式裡匯入它｜${version}｜${fs.existsSync(mark) ? "執行了" : "沒有"}`);
    console.log(`　　對它跑 npm audit：${/found \d+ vulnerabilities/.exec((await npm(["audit"], dir)).text)?.[0] ?? "沒有結果"}`);
  }
  return fs.existsSync(path.join(dir, "package-lock.json")) ? fs.readFileSync(path.join(dir, "package-lock.json"), "utf8") : "";
}
try {
  fs.writeFileSync(path.join(root, "empty"), "");
  await pack("1.0.0");
  await pack("1.0.1");
  console.log("設定｜裝到的版本｜套件裡的程式在安裝時執行了嗎");
  await attempt("預設", "", ["install", "clock"]);
  await attempt("只有 ignore-scripts=true", "ignore-scripts=true", ["install", "clock"]);
  const lock = await attempt("只有 min-release-age=3", "min-release-age=3", ["install", "clock"]);
  await attempt("同上，但指名要 1.0.1", "min-release-age=3", ["install", "clock@1.0.1"]);
  await attempt("有鎖定檔（1.0.0），npm ci", "", ["ci"], lock);
  integrity["1.0.0"] = meta("1.0.0").dist.integrity; // 套件庫的說明不變，檔案被換掉
  await pack("1.0.0", "-tampered");
  await attempt("有鎖定檔，但 1.0.0 的檔案被換過", "", ["ci"], lock);
} finally { server.closeAllConnections(); server.close(); fs.rmSync(root, { recursive: true, force: true }); }
