# 0056 — ESLint reads its types from TypeScript 7.1; the 6.0 package stays as its dependency

- Date: 2026-12-24 · Status: accepted · Carries out 0019; supersedes the parser part of 0016
- Context: TypeScript 7.1.2 is stable (2026-12-17). typescript-eslint 8.76 reads it only through
  an option it calls experimental (`EXPERIMENTAL_backend`), and refuses to start that backend
  unless `typescript` 6.0 is installed beside it.
- Decision: `@typescript/native` (npm alias of `typescript` 7.1) is the compiler and ESLint's
  source of types. `typescript` 6.0 stays in `package.json` only because typescript-eslint
  requires it; it goes, with its Dependabot `ignore`, when that ends. Checked: both backends
  give the same 12 findings on a file of deliberate faults, and none on the project.
- Rejected: waiting for the option to be stable (0019 asks for the move now; the lock file
  pins the version, and CI goes red if an update drops the option).

Copyright (c) 2026 Almoon-D. All rights reserved.
