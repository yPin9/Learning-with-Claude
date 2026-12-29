// 全站唯一的 Trusted Types 政策。要產生受信任的網址只能從這裡，審查時看這一個檔案就好。
// TypeScript 7.1 的 DOM 型別還沒有 trustedTypes，自己宣告用到的部分。回傳值在執行時是 TrustedScriptURL，這裡寫成 string，才能交給 register()。
type Rules = { createScriptURL: (url: string) => string };
declare global {
  var trustedTypes: { createPolicy: (name: string, rules: Rules) => Rules } | undefined; // 舊瀏覽器沒有
}

const policy = globalThis.trustedTypes?.createPolicy("board", {
  createScriptURL(url) {
    if (url !== "/sw.js") throw new TypeError(`不允許載入 ${url}`);
    return url;
  },
});
export const workerUrl = () => policy?.createScriptURL("/sw.js") ?? "/sw.js";
