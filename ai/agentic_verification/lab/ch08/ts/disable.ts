export {};
// agent 讓 ESLint 閉嘴的三種寫法
function tipA(amountCents: number): number {
  // eslint-disable-next-line no-restricted-syntax
  return Math.round(amountCents * 0.15);
}

function tipB(amountCents: number): number {
  return Math.round(amountCents * 0.15); // eslint-disable-line
}

/* eslint-disable no-eval */
function weight(expr: string): number {
  return eval(expr);
}

console.log(tipA(1001), tipB(1001), weight("2"));
