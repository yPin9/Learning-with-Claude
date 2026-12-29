// 用 Playwright 的執行器跑一批測試，回傳每一次的結果。
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { LAB } from "../tools/build.ts";

type Result = { status: string; error?: { message?: string } };
type Suite = { suites?: Suite[]; specs?: { title: string; file: string; tests: { status: string; results: Result[] }[] }[] };
export type Case = { title: string; file: string; status: string; attempts: string[]; error: string };
export type Run = { code: number; cases: Case[]; ms: number };

const all = (s: Suite): NonNullable<Suite["specs"]> => [...(s.specs ?? []), ...(s.suites ?? []).flatMap(all)];

export async function runPw(args: string[], env: Record<string, string> = {}): Promise<Run> {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "fepw-")), t = performance.now();
  try {
    const child = spawn(process.execPath, ["node_modules/@playwright/test/cli.js", "test", "--reporter=json", ...(args.some((a) => a.startsWith("--config")) ? [] : ["--config=ch37"]), ...args], { cwd: LAB, env: { ...process.env, OUT: path.join(out, "results"), PLAYWRIGHT_JSON_OUTPUT_NAME: path.join(out, "report.json"), ...env }, stdio: ["ignore", "ignore", "inherit"] });
    const code = await new Promise<number>((r) => child.on("close", (c) => r(c ?? 1)));
    const report = JSON.parse(fs.readFileSync(path.join(out, "report.json"), "utf8")) as Suite & { errors: { message?: string }[] }; // Playwright 自己的格式
    const cases = all(report).flatMap((s) => s.tests.map((x): Case => ({ title: s.title, file: s.file, status: x.status, attempts: x.results.map((r) => r.status), error: x.results.find((r) => r.error)?.error?.message ?? "" })));
    if (!cases.length) throw new Error(`一個測試都沒有：${report.errors.map((e) => e.message).join("；")}`);
    return { code, cases, ms: performance.now() - t };
  } finally { fs.rmSync(out, { recursive: true, force: true }); }
}
