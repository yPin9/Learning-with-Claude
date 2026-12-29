// 量測腳本要讀的資料。放在全域變數，外面的 Playwright 才拿得到。
export type Seen = {
  commits: { phase: string; actual: number; base: number }[];
  inp: { value: number; target: string; delay: number; handling: number; painting: number }[];
};
declare global { var __seen: Seen }
