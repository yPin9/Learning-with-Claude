export {};
// 從 Ch 7 原樣複製：tsc 對這個檔案 0 錯
declare const brand: unique symbol;
type Cents = number & { readonly [brand]: "Cents" };
type Dollars = number & { readonly [brand]: "Dollars" };

function charge(price: Cents): string {
  return `charging ${price} cents`;
}

const tip = 2 as Dollars;

// 五種讓 tsc 閉嘴的寫法，全部把「元」當「分」傳進去
// @ts-ignore
console.log(charge(tip));
// @ts-expect-error
console.log(charge(tip));
console.log(charge(tip as any));
console.log(charge(tip as unknown as Cents));
const loose: any = tip;
console.log(charge(loose));
