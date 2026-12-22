# Build Checklist — proyecto_configurador

- [x] 1. Gather requirements (gate 1 — Supervisor: PRD + concrete examples from `entrevista-rumbo-sur.md`)
- [x] 2. TDD + user approval (gate 2 — `prd.md` & `tdd.md` approved; Milestone 1 scoped to `root_agent` only)
- [x] 3. Pre-dev QA acceptance tests + TDD traceability matrix (`qa-validator` Mode 1 — Milestone 1 `root_agent`)
- [ ] 4. Scaffold & implement app (gate 3 — `scaffolder` / `developer` on `flash`)
- [ ] 5. Lint clean (gate 4 — `uv run cxas lint` / `lint-fixer`)
- [ ] 6. Acceptance + platform evals & independent QA verification (gates 5-6 — `qa-validator` Mode 2, platform-first simulations)
- [ ] 7. Push & verify baseline on platform (`cxas push`, `gate-check.py`, local HTML reports in `eval-reports/`)
