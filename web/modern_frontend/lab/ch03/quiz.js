// 順序題。這個檔案原封不動在瀏覽器與 Node 各跑一次；瀏覽器用傳統 <script> 載入。
log("1 同步：開頭");

setTimeout(() => log("2 setTimeout 0"), 0);

Promise.resolve()
  .then(() => log("3 then 第一棒"))
  .then(() => log("4 then 第二棒"));

(async () => {
  log("5 async 函式：await 之前");
  await null;
  log("6 async 函式：await 之後");
})();

queueMicrotask(() => log("7 queueMicrotask"));

log("8 同步：結尾");
