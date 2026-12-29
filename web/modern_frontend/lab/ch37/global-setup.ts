// 整次執行只打包一次。環境變數會傳給每個 worker。
import { buildApp } from "../tools/build.ts";

export default async function setup() {
  const overlays = (process.env.OVERLAYS ?? "answers/fixed,ch37/soon").split(",").filter(Boolean);
  const built = await buildApp({ overlays });
  process.env.APP_DIR = built.dir;
  return () => built.cleanup();
}
