// 從頭走一遍：真的排程板、真的壞資料、正式版打包，錯誤送到後端再還原。
import { stampHtml } from "../ch34/plugins.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { events, fingerprint, locate, takeMaps, until } from "./receive.ts";

const built = await buildApp({ overlays: ["ch42/app"], plugins: [stampHtml("2026-12-02.1")], config: { build: { sourcemap: "hidden" } } });
const maps = takeMaps(built.dir);
try {
  await stage({ built, server: { seed: "dirty" } }, async ({ page, server, url }) => {
    await page.getByRole("button", { name: "後一天" }).click();
    await until(() => server.reports.length > 0);
    const e = events(server.reports)[0]!;
    console.log(`瀏覽器送來的（版本 ${e.version}，頁面 ${e.path}，${e.kind}，${e.count} 次）\n${e.name}: ${e.message}`);
    for (const f of e.frames.slice(0, 5)) console.log(`  ${f.fn}  ${f.file}:${f.line}:${f.col}`);
    console.log(`  ……共 ${e.frames.length} 格`);
    const places = locate(e.frames, maps), own = places.filter((p) => p.own);
    console.log("還原之後");
    for (const p of own) console.log(`  ${p.file}:${p.line}  ${p.text}`);
    console.log(`  （另外 ${places.length - own.length} 格在 ${[...new Set(places.filter((p) => !p.own).map((p) => p.file.replace(/^node_modules\/((@[^/]+\/)?[^/]+).*/, "$1")))].join("、")}）`);
    console.log(`元件從裡到外：${[...new Set(locate(e.tree, maps).filter((p) => p.own).map((p) => `${p.file.replace("app/src/", "")}:${p.line}`))].join(" ← ")}`);
    console.log(`指紋：${fingerprint(e, places)}`);
    check("還原到真正的位置", own[0]?.file === "shared/domain.ts" && own[0].text.includes("t.split"));
    const js = built.assets.find((a) => a.name.endsWith(".js"))!.name;
    check("使用者拿不到 source map", (await fetch(`${url}/${js}.map`)).status === 404);
    check("報告裡沒有主旨、姓名、日期", !/面談|淑芬|怡君|\d{4}-\d\d-\d\d(?!\.)/.test(JSON.stringify(e)));
  });
} finally { built.cleanup(); }
finish();
