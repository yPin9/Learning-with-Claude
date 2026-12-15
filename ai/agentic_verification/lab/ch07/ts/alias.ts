export {}; // 讓這個檔案成為獨立模組，名稱不會和其他範例檔衝突
// 型別別名（type alias）只是換個名字：Cents 和 Dollars 都還是 number，可以互相混用。
type Cents = number;
type Dollars = number;

function charge(price: Cents): string {
  return `charging ${price} cents`;
}

const tip: Dollars = 2;
console.log(charge(tip)); // 2 元被當成 2 分，tsc 不會說話
