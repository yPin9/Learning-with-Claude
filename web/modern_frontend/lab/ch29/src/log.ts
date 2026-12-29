// 腳本會讀 window.log。
declare global { var log: string[]; }
globalThis.log = [];
export const note = (text: string) => { globalThis.log.push(text); };
