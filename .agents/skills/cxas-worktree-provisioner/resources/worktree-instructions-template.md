# TODO — {{TITLE}}

> **Propósito:** {{PURPOSE}}
>
> **Nota de ciclo de vida:** Este fichero (`.worktree-instructions.md`) es **táctico, efímero y gitignored**; existe únicamente mientras dure este worktree y actúa como checklist ATDD activo (sustituyendo a `todo.md` dentro del worktree para evitar conflictos entre carriles). **No duplica ni sustituye a `prd.md` ni a `tdd.md`**: toda decisión permanente de requisitos, arquitectura o trazabilidad de tests debe quedar consolidada en `prd.md` / `tdd.md`.

---

## Lectura Obligatoria Antes de Empezar (Pre-Flight Bloqueante)

> **IMPORTANTE:** Las skills usan *progressive disclosure* y **no se cargan automáticamente** al abrir este worktree. Antes de editar código o redactar tests, **LEE obligatoriamente** estos ficheros:
>
> 1. `.agents/skills/cxas-agent-foundry/SKILL.md` *(ciclo de vida CXAS, estructura de agentes, callbacks, tools, lint y evals — siempre respetando la Simulation Cost Policy de `AGENTS.md`)*.
> 2. `.agents/skills/cxas-sim-eval/SKILL.md` *(obligatorio si este carril crea, convierte o enriquece simulaciones a partir de goldens)*.
> 3. `.agents/rules/cxas-development-standards.md` *(estándares transversales de desarrollo CXAS)*.

---

## Contexto del Worktree y Entorno Aislado

| Campo | Valor |
| --- | --- |
| **Proyecto** | `{{PROJECT}}` (`{{APP_DIR}}`) |
| **Rama de trabajo** | `{{BRANCH}}` |
| **Rama base** | `{{BASE_BRANCH}}` |
| **Rama destino (PR)** | `{{TARGET_PR_BRANCH}}` |
| **Directorio del worktree** | `{{WORKTREE_PATH}}` |
| **App CXAS aislada** | `{{CXAS_APP_NAME}}` |
| **CXAS App ID** | `{{CXAS_APP_ID}}` |
| **Fichero de instrucciones** | `{{INSTRUCTIONS_REL_PATH}}` |

---

## Reglas de Alcance y Aislamiento (Anti-Conflicto)

- **Archivos propios (exclusivos de este worktree/carril):**
{{OWNED_FILES_BULLETS}}
- **Prohibido editar en este carril (para evitar conflictos con otros worktrees paralelos):**
{{FORBIDDEN_FILES_BULLETS}}

---

## Referencias de Diseño y Requisitos

- **PRD:** {{PRD_REFS}}
- **TDD:** {{TDD_REFS}}
- **Estándares transversales obligatorios:** `.agents/rules/cxas-development-standards.md`
- **Flujo multi-agente y política de costes:** `AGENTS.md`

---

## Estándares Obligatorios a Cumplir

- **Global Instructions:** no duplicar instrucciones transversales (tono, formato de canal, aviso legal, guardrails globales) en `agents/<agente>/instruction.txt`; ubicarlas en `cxas_app/global_instruction.txt`.
- **Descripciones obligatorias y sin acrónimos internos:** todo subagente y tool/toolset nuevo debe llevar `"description"` (o docstring en `PythonFunction`) en lenguaje natural claro del dominio, sin códigos internos (`UC*`, `REQ-*`, `POL-*`, `E*`, `T*`).
- **Dynamic Standard Architecture & Data Facade:** mantener `instruction.txt` ligero con delimitadores XML (`<constraints>`, `<guidelines>`, `<user_data>`), mover lógica condicional de estado a `before_agent_callback` (`${current_instructions}`) y filtrar respuestas técnicas / devolver `agent_action` ante errores en tools o `after_tool_callback`.
- **Comentarios y docstrings:** documentar todas las funciones, métodos y clases (incluidas privadas `_...`) y bloques lógicos no triviales.
- **Callbacks sincronizados:** si se modifican callbacks, ejecutar `.agents/skills/cxas-agent-foundry/scripts/sync-callbacks.py`.
- **Política de costes de simulaciones:** ejecutar siempre las simulaciones en la plataforma CXAS (`.github/scripts/run_platform_scenarios.py` / `run_platform_goldens.py`), nunca mediante loops de Sessions API.

---

## Checklist ATDD

- [ ] **0. Verificación del entorno aislado:**
  - Confirmar que `.venv/`, `.active-project`, `{{APP_DIR}}/environment.json` y `{{APP_DIR}}/gecx-config.json` existen como archivos/directorios locales reales (sin symlinks externos).
  - Si `CXAS App ID` está vacío, crear la branch app aislada con `uv run cxas branch` y actualizar `{{APP_DIR}}/gecx-config.json`.
- [ ] **1. QA Pre-Dev (`qa-validator` Mode 1):**
  - Escribir los tests de aceptación (unitarios, tool tests, callback tests, goldens y/o simulaciones) desde los requisitos del PRD/TDD.
  - Verificar la lista de **CES Judgeability** y actualizar la matriz de trazabilidad en `tdd.md` (si forma parte del alcance).
- [ ] **2. Implementación (`developer`, `Model="flash"`):**
  - Implementar la funcionalidad respetando estrictamente los archivos propios del carril.
  - Validar en local y contra la app CXAS aislada: `uv run cxas lint`, `uv run pytest`, `uv run cxas push` y smoke test (`1 run`) sobre goldens y simulaciones afectadas.
- [ ] **3. QA Post-Dev (`qa-validator` Mode 2 Full / Delta):**
  - Auditoría completa de `git diff`, estándares transversales, suites deterministas al 100%, goldens en batch y simulaciones en plataforma (`--runs 3 --min-pass-rate 0.9`).
- [ ] **4. Sincronización pre-PR y entrega:**
  - Ejecutar `git fetch origin {{TARGET_PR_BRANCH}}` y, si hay commits nuevos, `git merge origin/{{TARGET_PR_BRANCH}} --no-edit` + re-validación antes de hacer push y abrir la PR hacia `{{TARGET_PR_BRANCH}}`.

---

## Criterio de Done (Definition of Done)

- Todos los archivos modificados pertenecen exclusivamente al alcance de este carril.
- `uv run cxas lint` sin errores y `uv run pytest` + tests deterministas al 100%.
- `qa-validator` emite veredicto **PASS** en Mode 2.
- Sin secretos ni archivos locales gitignored rastreados (`gecx-config.json`, `environment.json`, `.active-project`, `.env`, `.venv`).
- PR abierta hacia `{{TARGET_PR_BRANCH}}` con checks de CI y `PR Regression Review` en verde.
