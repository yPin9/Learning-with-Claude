// 把同一批測試跑在不同版本的 app 上。用法：node ch36/run-tests.ts <測試檔片段> [overlay 目錄 …]
import path from "node:path";
import { startVitest, type Reporter } from "vitest/node";
import { compose, LAB } from "../tools/build.ts";

export type Case = { file: string; name: string; ok: boolean; ms: number; why: string };
export async function runTests(filter: string, overlays: string[] = []): Promise<{ cases: Case[]; ms: number }> {
  const { dir, cleanup } = compose("app", overlays), cases: Case[] = [], t = performance.now();
  const reporter: Reporter = {
    onTestCaseResult(test) {
      const { state, errors } = test.result(), why = errors?.[0]?.message.split("\n")[0] ?? "";
      cases.push({ file: path.basename(test.module.moduleId), name: test.name, ok: state === "passed", ms: test.diagnostic()?.duration ?? 0, why });
    },
  };
  try {
    const vitest = await startVitest("test", [filter], { root: LAB, watch: false, css: true, reporters: [reporter], dangerouslyIgnoreUnhandledErrors: true }, {
      resolve: { alias: { "@app": path.join(dir, "app/src") } }, // 換掉設定檔裡的 @app，測試檔不用改
    });
    await vitest.close();
  } finally { cleanup(); }
  process.exitCode = 0; // 有測試失敗時 Vitest 會設成 1；要不要算失敗由呼叫的人決定
  if (!cases.length) throw new Error(`「${filter}」沒有跑到任何測試`);
  return { cases, ms: performance.now() - t };
}

if (import.meta.main) {
  const [filter = "ch36/tests", ...overlays] = process.argv.slice(2), { cases } = await runTests(filter, overlays);
  for (const c of cases) console.log(`${c.ok ? "通過" : "失敗"}  ${c.file.padEnd(22)} ${c.name}（${c.ms.toFixed(0)} ms）${c.why ? `\n      ${c.why.slice(0, 160)}` : ""}`);
  process.exitCode = cases.some((c) => !c.ok) ? 1 : 0;
}
