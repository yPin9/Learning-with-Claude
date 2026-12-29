import { label as clock } from "./clock.ts";

// 參數剛好也叫 label。原始檔裡沒有衝突，因為匯入時改名成 clock 了。
export const show = (label: string): string => `${label}：${clock(9)} 起有空`;
