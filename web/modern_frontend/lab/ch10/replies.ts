// 三種壞回應交給 v1 和修正版的 api.ts，看呼叫端收到什麼。fetch 換成假的，不必開瀏覽器。
import path from "node:path";
import { pathToFileURL } from "node:url";
import { compose } from "../tools/build.ts";

type Api = { getRooms: () => Promise<unknown> };
const load = async (overlays: string[]): Promise<Api> => {
  const { dir } = compose("app", overlays); // 程序結束時會自己清掉
  return await import(pathToFileURL(path.join(dir, "app/src/api.ts")).href) as Api; // 只用 getRooms，兩版都有
};
const REPLIES: [string, () => Response][] = [
  ["502，閘道回 HTML", () => new Response("<html>Bad Gateway</html>", { status: 502 })],
  ["200，多包了一層", () => Response.json({ rooms: [] })],
  ["200，capacity 變成字串", () => Response.json([{ id: "taipei", name: "Taipei", capacity: "6", equipment: [] }])],
];
const versions = { "v1  ": await load([]), 修正版: await load(["ch10/app"]) };
for (const [name, reply] of REPLIES) {
  console.log(name);
  globalThis.fetch = async () => reply();
  for (const [version, api] of Object.entries(versions)) {
    const said = await api.getRooms().then((v) => `當成正常資料：${JSON.stringify(v).slice(0, 60)}`, (e: Error) => `${e.constructor.name}：${e.message}`);
    console.log(`  ${version}  ${said}`);
  }
}
