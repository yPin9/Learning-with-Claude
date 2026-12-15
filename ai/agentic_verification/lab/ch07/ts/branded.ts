export {}; // 讓這個檔案成為獨立模組，名稱不會和其他範例檔衝突
// branded type：在 number 上「黏」一個只存在於型別層的標籤，讓 Cents 和 Dollars 互不相容。
declare const brand: unique symbol;
type Brand<T, B extends string> = T & { readonly [brand]: B };

type Cents = Brand<number, "Cents">;
type Dollars = Brand<number, "Dollars">;

// 唯一合法的入口（smart constructor）：檢查完才貼標籤
function cents(n: number): Cents {
  if (!Number.isSafeInteger(n)) throw new RangeError(`not an integer amount: ${n}`);
  return n as Cents;
}
function dollars(n: number): Dollars {
  if (!Number.isSafeInteger(n)) throw new RangeError(`not an integer amount: ${n}`);
  return n as Dollars;
}
function toCents(d: Dollars): Cents {
  return cents(d * 100);
}

function charge(price: Cents): string {
  return `charging ${price} cents`;
}

const tip = dollars(2);
console.log(charge(toCents(tip))); // 正確：先換算
console.log(charge(tip)); // 錯：元當成分
console.log(charge(1250)); // 錯：裸 number 沒有經過 cents()
