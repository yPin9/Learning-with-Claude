export {};
// 語法規則的極限：同樣的浮點算錢，換個寫法就過；不是錢的東西反而被擋
function tipAliased(amountCents: number): number {
  const x = amountCents; // 1. 換個變數名
  return Math.round(x * 0.15);
}

function parsePrice(input: string): number {
  return Number.parseFloat(input) * 100; // 2. Number.parseFloat 不是 parseFloat
}

function halfOfGuests(amountOfGuests: number): number {
  return amountOfGuests * 0.5; // 3. 誤報：人數不是金額，但名字裡有 amount
}

console.log(tipAliased(1001), parsePrice("19.99"), halfOfGuests(4));
