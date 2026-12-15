export {};
// 金額一律以「分」為單位的整數。下面是 agent 常寫出來、型別完全正確的浮點算錢法。
type Cents = number;

function tip(amountCents: Cents): Cents {
  return Math.round(amountCents * 0.15); // 1. 浮點乘法
}

function parsePrice(input: string): Cents {
  return parseFloat(input) * 100; // 2. parseFloat 再乘 100
}

function show(amountCents: Cents): string {
  return (amountCents / 100).toFixed(2); // 3. 轉成元再 toFixed
}

function weight(expr: string): number {
  return eval(expr); // 4. eval 外部輸入
}

const ratio = 0.5; // 不是金額，不該被擋
console.log(tip(1001), parsePrice("19.99"), parsePrice("1.15"), show(1005), weight("1/2*2"), ratio);
