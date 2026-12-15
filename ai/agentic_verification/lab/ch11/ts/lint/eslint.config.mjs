// 補位：禁止路徑不是字串常值的動態 import（dependency-cruiser 看不到這種）
import tseslint from "typescript-eslint";

export default [
  { files: ["**/*.ts"], languageOptions: { parser: tseslint.parser } },
  {
    files: ["**/*.ts"],
    rules: {
      "no-restricted-syntax": ["error", {
        selector: "ImportExpression > TemplateLiteral[expressions.length>0], ImportExpression > :not(Literal, TemplateLiteral)",
        message: "動態 import 的路徑必須是字串常值，否則依賴檢查器看不到。",
      }],
    },
  },
];
