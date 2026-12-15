export {};
// 不給任何 tsconfig，看 tsc 6.0 預設會不會報錯
function double(x) { return x * 2; }
const xs: number[] = [1];
const y: number = xs[5];
let s: string = null;
console.log(double(1), y, s);
