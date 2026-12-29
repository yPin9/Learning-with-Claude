// 本章比較的幾種版本：各自要疊哪些目錄。
const BASE = ["ch15/app", "ch16/app", "ch17/app"];
export const VERSIONS: Record<string, string[]> = {
  "v1": [],
  "前三章": BASE,
  "只加 memo": [...BASE, "ch18/memo"],
  "拆了 context，value 每次重建": [...BASE, "ch18/app", "ch18/loose"],
  "拆了，每格自己讀選取": [...BASE, "ch18/app", "ch18/wide"],
  "ch18/app": [...BASE, "ch18/app"],
  "自寫 store": [...BASE, "ch18/store"],
  "Zustand": [...BASE, "ch18/store", "ch18/zustand"],
};
