// 要上線的那一份怎麼做出來。關卡只測這個函式的產物。現在它只有打包，其餘照 contract.ts 補。
import { buildApp } from "../../tools/build.ts";
import type { MakeRelease } from "../contract.ts";

export const release: MakeRelease = async ({ root, plugins = [] }) => {
  const built = await buildApp({ root, plugins });
  return { dir: built.dir, version: "", maps: new Map(), csp: () => "", cleanup: built.cleanup };
};
