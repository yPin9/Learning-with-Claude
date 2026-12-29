// 閉包記住的是「變數」，不是「當時的值」。
const waitAll = () => new Promise((r) => setTimeout(r, 5));

const withVar: number[] = [], withLet: number[] = [];
for (var i = 0; i < 3; i++) setTimeout(() => withVar.push(i));
for (let j = 0; j < 3; j++) setTimeout(() => withLet.push(j));
await waitAll();
console.log(`var：${withVar.join(" ")}`);
console.log(`let：${withLet.join(" ")}`);

// 每呼叫一次 board()，就有一組新的 date。按鈕拿到哪一組，就一直是哪一組。
function board(date: string) {
  return { title: `標題 ${date}`, onClick: () => `送出的日期 ${date}` };
}
const first = board("2026-12-02");
const second = board("2026-12-03");
console.log(`畫面換成「${second.title}」，但留著第一次的按鈕：${first.onClick()}`);

// 共用同一個變數的兩個函式，看得到彼此的修改。
function counter() {
  let n = 0;
  return { add: () => ++n, read: () => n };
}
const a = counter(), b = counter();
a.add(); a.add(); b.add();
console.log(`a 是 ${a.read()}，b 是 ${b.read()}`);
export {}; // 讓 TypeScript 知道這是模組，最外層才能用 await
