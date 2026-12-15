export {};
declare const brand: unique symbol;
type Cents = number & { readonly [brand]: "Cents" };

// branded number 相加之後，結果的型別是 number，不再是 Cents
function add(a: Cents, b: Cents): Cents {
  return a + b;
}
console.log(add(1 as Cents, 2 as Cents));
