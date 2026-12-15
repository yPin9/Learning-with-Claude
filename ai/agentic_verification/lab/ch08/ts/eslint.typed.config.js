// 需要型別資訊的規則：ESLint 透過 typescript-eslint 呼叫 TypeScript 編譯器取得每個節點的型別
import tseslint from "typescript-eslint";

export default [
  ...tseslint.configs.recommendedTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: { allowDefaultProject: ["json_any.ts"] },
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
];
