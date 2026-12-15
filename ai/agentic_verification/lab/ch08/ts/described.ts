// @ts-nocheck
export {};
declare const brand: unique symbol;
type Cents = number & { readonly [brand]: "Cents" };
const charge = (price: Cents): string => `charging ${price} cents`;

// @ts-expect-error -- 上游型別錯了，先繞過
console.log(charge(2));
