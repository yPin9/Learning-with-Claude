export {};
declare const brand: unique symbol;
type Cents = number & { readonly [brand]: "Cents" };
type Weights = readonly [number, ...number[]]; // 至少一個元素的陣列

type SplitRequest = { amount: Cents; weights: Weights };

// parse, don't validate：吃 unknown，吐出「型別保證合法」的值；失敗就丟錯
function parseRequest(raw: unknown): SplitRequest {
  if (typeof raw !== "object" || raw === null) throw new TypeError("body must be an object");
  const { amount, weights } = raw as Record<string, unknown>;
  if (typeof amount !== "number" || !Number.isSafeInteger(amount)) throw new TypeError("amount must be integer cents");
  if (!Array.isArray(weights) || weights.length === 0) throw new TypeError("weights must be a non-empty array");
  if (!weights.every((w): w is number => typeof w === "number" && Number.isSafeInteger(w) && w >= 0))
    throw new TypeError("weights must be non-negative integers");
  return { amount: amount as Cents, weights: weights as unknown as Weights };
}

function firstShare(req: SplitRequest): number {
  return req.weights[0]; // Weights 保證至少一個元素，noUncheckedIndexedAccess 不會報錯
}

const body: unknown = JSON.parse('{"amount": "1001", "weights": [1, 1, 1]}');
// console.log(body.amount);  // 打開這行：error TS18046: 'body' is of type 'unknown'.
for (const text of ['{"amount": 1001, "weights": [1, 1, 1]}', '{"amount": "1001", "weights": [1]}', '{"amount": 1001, "weights": []}']) {
  try {
    console.log("ok   ", firstShare(parseRequest(JSON.parse(text))));
  } catch (e) {
    console.log("rejected", (e as Error).message);
  }
}
void body;
