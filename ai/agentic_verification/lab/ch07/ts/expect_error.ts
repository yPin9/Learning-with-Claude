export {};
// 型別錯誤已經被修好了，但兩個註解還留著
const fixed: number = 1;
// @ts-ignore
console.log(fixed);
// @ts-expect-error
console.log(fixed);
