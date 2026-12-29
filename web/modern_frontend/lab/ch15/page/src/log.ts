// 每件事都寫進 window.log，讓腳本讀。在渲染裡寫紀錄是量測用的例外，正式程式不要這樣做。
declare global { var log: string[]; }
globalThis.log = [];
export const note = (text: string) => { globalThis.log.push(text); };
