// 同一件事在 JavaScript 的預設語意
console.log("7", [10, 9, 1].sort());              // 預設把元素轉成字串再比
console.log("8", [10, 9, 1].sort((a, b) => a - b));
console.log("9", Math.round(2.5), Math.round(-2.5));
console.log("10", "10" < "9", 10 < 9);
