// 把練習的頁面和某個目錄裡的 Picker.tsx 打包在一起。頁面匯入 "@picker"，這裡決定它指到誰。
import fs from "node:fs";
import path from "node:path";
import { buildApp, LAB, type Built } from "../tools/build.ts";

/** 找出 Picker.tsx 的絕對路徑；找不到就說怎麼開始。 */
export function pickerFile(dir: string | undefined): string {
  const file = path.resolve(dir ?? "practice-d/my-picker", "Picker.tsx");
  if (fs.existsSync(file)) return file;
  console.error(`找不到 ${path.relative(LAB, file)}。先執行：cp -R practice-d/starter practice-d/my-picker`);
  process.exit(2);
}

export const buildPicker = (file: string, mode: "development" | "production" = "development"): Promise<Built> =>
  buildApp({ root: "practice-d", mode, minify: mode === "production", config: { resolve: { alias: { "@picker": file } } } });
