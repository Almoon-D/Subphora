// Copyright (c) 2026 Almoon-D. All rights reserved.
// ESLint with type information. typescript-eslint reads the types from TypeScript 7.1
// (`@typescript/native`), the compiler `npm run typecheck` runs; the `typescript` 6.0 package
// stays because typescript-eslint requires it beside that backend (decision 0056).
import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "node_modules", "test-results", "playwright-report"] },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  reactHooks.configs.flat["recommended-latest"],
  {
    languageOptions: {
      globals: { ...globals.browser },
      parserOptions: {
        projectService: { EXPERIMENTAL_backend: "tsgo" },
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  {
    files: ["eslint.config.js"],
    extends: [tseslint.configs.disableTypeChecked],
    languageOptions: { globals: { ...globals.node } },
  },
);
