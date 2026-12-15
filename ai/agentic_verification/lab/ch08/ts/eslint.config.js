// ESLint 10 flat config：陣列裡每個物件是一層設定，後面的覆蓋前面的
import js from "@eslint/js";
import tseslint from "typescript-eslint";

const MONEY = "/(cents|amount|price|minor)/i"; // 名字像金額的變數

export default [
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.ts"],
    rules: {
      "no-eval": "error",
      "no-restricted-syntax": [
        "error",
        {
          selector: `BinaryExpression[operator=/^[*\\/]$/]:has(Identifier[name=${MONEY}]):has(Literal[raw=/\\./])`,
          message: "金額（分）不准乘除浮點數。比例請用 applyRate(cents, num, den)，它用整數運算並五捨六入到分。",
        },
        {
          selector: "CallExpression[callee.name='parseFloat']",
          message: "不准用 parseFloat 解析金額。請用 parseCents(text)，它會拒絕超過兩位的小數。",
        },
        {
          selector: "CallExpression[callee.property.name='toFixed']",
          message: "toFixed 用浮點數捨入。顯示金額請用 formatCents(cents)。",
        },
        {
          selector: "TSAsExpression > TSAsExpression.expression",
          message: "`as unknown as T` 是雙重斷言，等於關掉型別檢查。請寫解析函式（見 Ch 7 parseRequest）。",
        },
      ],
    },
  },
];
