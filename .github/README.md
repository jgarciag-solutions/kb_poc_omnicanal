# Guía de Convención de Ramas y Pipeline de CI/CD

Este documento define la **convención de ramas**, los **rulesets**, los **workflows de CI/CD** y la **configuración de pass gates** base para aplicaciones desarrolladas en **Google CXAS** dentro de este repositorio.

> **Extensibilidad por proyecto:** Esta guía vive en `core/main` como estándar reutilizable para futuros proyectos CXAS. Cada rama de proyecto (`<proyecto>/*`) hereda esta configuración y puede personalizar parámetros mediante **GitHub Environment Variables** sin tocar código, o bien introducir cambios propios de workflow/convenciones documentándolos en `<directorio_app>/CI_CD.md` (referenciado desde el [README.md](../README.md) raíz).

---

## 1. Convención de Ramas

Los namespaces de proyecto y sus carpetas se declaran en [project-branches.yml](project-branches.yml).

- `core/main`: Base común compartida (`README.md` plantilla, `AGENTS.md`, `.agents/`, `.github/`).
- `core/features/*`: Ramas de mejora sobre la base común (tooling, skills, workflows).
- `<proyecto>/main`: Rama de referencia/línea base de un proyecto (fuera del despliegue automático).
- `<proyecto>/env/*`: Ramas de entorno desplegables (`<proyecto>/env/dev`, `<proyecto>/env/qa`, `<proyecto>/env/stage`, `<proyecto>/env/prod`).
- `<proyecto>/features/*`: Ramas de desarrollo de funcionalidades aisladas que apuntan a `<proyecto>/env/dev` (auto-merge al pasar los checks).
- `<proyecto>/fixes/*`: Ramas de corrección rápida orientadas a `<proyecto>/env/dev` o `<proyecto>/env/qa`.

---

## 2. Matriz de Entornos y Flujo de Promoción

```text
<proyecto>/features/* ──(PR + squash + auto-merge)──▶ env/dev ──(push/merge)──▶ env/qa ──(PR + merge)──▶ env/stage ──(PR + merge)──▶ env/prod
```

| Entorno | Rama | Checks pre-merge (`on: pull_request`) | Ramas origen permitidas | Ruleset base | Acciones post-merge (`on: push` / `PR closed`) |
| --- | --- | --- | --- | --- | --- |
| **DEV** | `*/env/dev` | `Lint & Unit Tests` + `PR Regression Review` (auto-merge `--auto --squash`) | Cualquiera (habitualmente `*/features/*`, `*/fixes/*`) | PR obligatorio, **0 approvals** (ajustable), checks en verde + rama actualizada, solo `squash`, sin push directo ni borrado | CD rápido (`cxas push --create-version --overwrite`) + borrado de app efímera + borrado automático de rama feature |
| **QA** | `*/env/qa` | Ninguno (excluido de checks de PR para pruebas y ajustes ágiles) | Cualquiera (push directo permitido) | **Solo restricción de borrado** (evita que GitHub borre `qa` al mergear `qa → stage`) | CD rápido (`cxas push --create-version --overwrite`) |
| **STAGE** | `*/env/stage` | `Lint & Unit Tests` + `PR Regression Review` | **Solo `*/env/qa` o `*/env/dev`** | PR obligatorio, **0 approvals** (ajustable por equipo), checks en verde + rama actualizada, solo `merge commit`, sin push directo ni borrado | CD rápido (`cxas push --create-version --overwrite`) + borrado de app efímera |
| **PROD** | `*/env/prod` | `Lint & Unit Tests` + `PR Regression Review` | **Solo `*/env/stage`** | PR obligatorio, **0 approvals** (ajustable por equipo), checks en verde + rama actualizada, solo `merge commit`, sin push directo ni borrado | CD rápido (`cxas push --create-version --overwrite`, crea versión inmutable sin cambiar el tráfico en vivo) + borrado de app efímera |

---

## 3. Workflows y Scripts

1. **[ci-core.yml](workflows/ci-core.yml)**: Valida `.github/`, `.agents/`, sintaxis YAML/Python e higiene de secretos en `core/main` y `core/features/**`.
2. **[ci-project.yml](workflows/ci-project.yml)**: Se ejecuta `on: pull_request` hacia `*/env/dev`, `*/env/stage`, `*/env/prod` y `*/features/**`. Valida la rama origen permitida en `stage`/`prod`, higiene de secretos, `pytest` y `cxas lint`. Reporta el check **`Lint & Unit Tests`**.
3. **[pr-regression-review.yml](workflows/pr-regression-review.yml)**: Se ejecuta `on: pull_request` hacia `*/env/dev`, `*/env/stage` y `*/env/prod` sobre el commit de merge virtual de GitHub. Valida la rama origen, habilita auto-merge (`--auto --squash`) en `*/env/dev` mediante `PROMOTION_PAT` / `PROMOTION_APP_*`, despliega en una app efímera aislada (`<CXAS_APP_NAME>-pr-<N>`), ejecuta tests deterministas, goldens en batch y simulaciones en plataforma, y publica/actualiza un comentario resumen en la PR. Reporta el check **`PR Regression Review`**.
4. **[pr-preview-cleanup.yml](workflows/pr-preview-cleanup.yml)**: Elimina automáticamente la app efímera (`<CXAS_APP_NAME>-pr-<N>`) cuando la PR hacia `*/env/dev`, `*/env/stage` o `*/env/prod` se mergea o se cierra.
5. **[cd-deploy-env.yml](workflows/cd-deploy-env.yml)**: Se ejecuta `on: push` en `*/env/*` (`dev`, `qa`, `stage`, `prod`) usando el GitHub Environment `<proyecto>-<env>`. Ejecuta un despliegue rápido (`cxas lint` + `cxas push --create-version --overwrite`, creando la app automáticamente si no existe). Las evaluaciones completas post-despliegue solo se ejecutan bajo demanda vía `workflow_dispatch` (`run_platform_evals=true`).
6. **[promote-pr.yml](workflows/promote-pr.yml)**: Workflow manual (`workflow_dispatch`) opcional para abrir PRs de promoción hacia arriba (`dev → qa → stage → prod`) o back-merge hacia abajo (`qa → dev`, `stage → qa`, `prod → stage`).
7. **[run_platform_goldens.py](scripts/run_platform_goldens.py)**: Ejecuta los goldens en plataforma agrupados en lotes paralelos (`--golden-parallel`, por defecto `20`) para evitar la ejecución secuencial uno a uno.
8. **[run_platform_scenarios.py](scripts/run_platform_scenarios.py)**: Sincroniza `evals/simulations/*.yaml` como escenarios nativos `ces_v1beta.Evaluation.Scenario` y los ejecuta en plataforma (`--runs`, por defecto `3`) sin coste de Sessions API.
9. **[compute_semver.py](scripts/compute_semver.py)**: Calcula automáticamente la versión **SemVer 2.0.0** de la aplicación a partir del último tag `<proyecto>/vX.Y.Z` y los **Conventional Commits** posteriores, generando `--version-name`, `--version-description` y el tag Git para `prod`.

---

## 4. Estándar de Versionado (SemVer 2.0.0 + Conventional Commits)

El versionado es **automático e independiente por proyecto**, calculado por [compute_semver.py](scripts/compute_semver.py) dentro de [cd-deploy-env.yml](workflows/cd-deploy-env.yml) en cada despliegue (`dev`, `qa`, `stage`, `prod`).

### Reglas de incremento automático
Partiendo del último tag `<proyecto>/vX.Y.Z` en Git (o `0.0.0` si aún no existe ninguno), se inspeccionan los commits no-merge posteriores que afecten al directorio del proyecto (`<directorio_app>/`, con fallback al rango completo si solo cambiaron ficheros de configuración/CI):

| Tipo de commit (Conventional Commits) | Incremento SemVer | Ejemplo (`0.1.0 → ...`) |
| --- | --- | --- |
| `<tipo>!:`, `<tipo>(scope)!:` o `BREAKING CHANGE:` en el cuerpo | **MAJOR** (`X+1.0.0`) | `0.1.0 → 1.0.0` |
| `feat:` o `feat(scope):` | **MINOR** (`X.Y+1.0`) | `0.1.0 → 0.2.0` |
| `fix:`, `perf:`, `refactor:`, `chore:`, `docs:` u otros cambios | **PATCH** (`X.Y.Z+1`) | `0.1.0 → 0.1.1` |

> **Consejo práctico:** Como las PRs hacia `*/env/dev` se integran con **Squash and merge**, el **título de la PR** pasa a ser el mensaje del commit que determina el bump (`feat(pedidos): ...`, `fix(kb): ...`, `feat!(api): ...`). Si en algún momento quieres fijar manualmente un hito (por ejemplo `1.0.0`), crea el tag `<proyecto>/v1.0.0` en Git y las siguientes versiones continuarán automáticamente desde ahí (`1.0.1`, `1.1.0`, `2.0.0`).

### Formato en CXAS y tags en Git

| Entorno | `--version-name` en CXAS | Tag Git creado |
| --- | --- | --- |
| **DEV** | `vX.Y.Z-dev.<sha7>` (ej. `v0.2.0-dev.a3f9c12`) | No |
| **QA** | `vX.Y.Z-qa.<sha7>` (ej. `v0.2.0-qa.a3f9c12`) | No |
| **STAGE** | `vX.Y.Z-rc.<sha7>` (ej. `v0.2.0-rc.a3f9c12`) | No |
| **PROD** | **`vX.Y.Z`** (ej. `v0.2.0`) | **`<proyecto>/vX.Y.Z`** (anotado, automático tras `cxas push`) |

Todas las versiones creadas en CXAS incluyen en `--version-description` la trazabilidad completa:
```text
env=prod | version=v0.2.0 | commit=a3f9c12 | branch=<proyecto>/env/prod | run=46850219920
```
Esto permite comparar versiones (`uv run cxas versions compare --app-name <app> --source v0.1.0 --target v0.2.0`) y hacer rollback inmediato en la consola de CXAS.

---

## 5. Configuración de Pass Gates y `PR_SKIP_LLM_EVALS`

Todos los umbrales de regresión y el interruptor para omitir evaluaciones LLM se controlan mediante **GitHub Actions Variables** (sin necesidad de editar workflows ni hacer commits).

### Regla de precedencia
GitHub Actions resuelve `vars.<NOMBRE>` con precedencia **Environment > Repository**:
- Una variable definida en un **GitHub Environment** (`<proyecto>-dev`, `<proyecto>-stage`, `<proyecto>-prod`) sobrescribe a la variable de repositorio para ese entorno.
- Una variable definida a nivel de **Repository** actúa como valor global por defecto.

### Referencia de variables y valores por defecto en código

| Variable | Default en código | Ámbito recomendado | Qué controla | Archivos donde se lee |
| --- | --- | --- | --- | --- |
| `PR_SKIP_LLM_EVALS` | `false` (vacía) | Repository (o Environment) | Si vale `true`, omite goldens y simulaciones en `PR Regression Review` (cuentan como `PASS` para pruebas rápidas de tránsito). `cxas lint`, `pytest` y tests deterministas siguen ejecutándose. | [pr-regression-review.yml](workflows/pr-regression-review.yml) (`Run golden evaluations (batched)` y `Run platform simulations`) |
| `PR_DET_MIN_PASS_RATE` | `1.0` (100%) | Environment (`dev`, `stage`, `prod`) | Tasa mínima de aprobación (`0.0`–`1.0`) para tool tests y callback tests deterministas. | [pr-regression-review.yml](workflows/pr-regression-review.yml) (`Run deterministic tool and callback tests`) |
| `PR_GOLDENS_MIN_PASS_RATE` | `0.8` (80%) | Environment (`dev`, `stage`, `prod`) | Tasa mínima de aprobación (`0.0`–`1.0`) para evaluaciones golden. | [pr-regression-review.yml](workflows/pr-regression-review.yml), [cd-deploy-env.yml](workflows/cd-deploy-env.yml) (`workflow_dispatch`), [run_platform_goldens.py](scripts/run_platform_goldens.py) |
| `PR_GOLDENS_PARALLEL` | `20` | Environment (`dev`, `stage`, `prod`) | Número máximo de goldens ejecutados por lote en plataforma. | [pr-regression-review.yml](workflows/pr-regression-review.yml), [cd-deploy-env.yml](workflows/cd-deploy-env.yml) (`workflow_dispatch`), [run_platform_goldens.py](scripts/run_platform_goldens.py) |
| `PR_SIMS_MIN_PASS_RATE` | `0.8` (80%) | Environment (`dev`, `stage`, `prod`) | Tasa mínima de aprobación (`0.0`–`1.0`) para simulaciones de escenarios en plataforma. | [pr-regression-review.yml](workflows/pr-regression-review.yml), [cd-deploy-env.yml](workflows/cd-deploy-env.yml) (`workflow_dispatch`), [run_platform_scenarios.py](scripts/run_platform_scenarios.py) |
| `PR_SIMS_RUNS` | `3` | Environment (`dev`, `stage`, `prod`) | Número de ejecuciones en plataforma por cada escenario de simulación. | [pr-regression-review.yml](workflows/pr-regression-review.yml), [cd-deploy-env.yml](workflows/cd-deploy-env.yml) (`workflow_dispatch`), [run_platform_scenarios.py](scripts/run_platform_scenarios.py) |

### Cómo cambiarlas desde la UI de GitHub

- **A nivel global (ej. `PR_SKIP_LLM_EVALS`):**
  `Settings → Secrets and variables → Actions → Variables → Repository variables`
- **Por entorno (ej. exigir un gate más estricto en `prod` que en `dev`):**
  `Settings → Environments → <proyecto>-<entorno> → Environment variables`

### Cómo cambiarlas con `gh` CLI

```bash
# Desactivar temporalmente goldens y simulaciones (test rápido de tránsito)
gh variable set PR_SKIP_LLM_EVALS --body "true"

# Reactivar evaluaciones LLM (funcionamiento normal)
gh variable set PR_SKIP_LLM_EVALS --body "false"

# Ajustar pass gates para un entorno concreto (ejemplo: <proyecto>-prod)
gh variable set PR_DET_MIN_PASS_RATE     --env <proyecto>-prod --body "1.0"
gh variable set PR_GOLDENS_MIN_PASS_RATE --env <proyecto>-prod --body "0.9"
gh variable set PR_GOLDENS_PARALLEL      --env <proyecto>-prod --body "20"
gh variable set PR_SIMS_MIN_PASS_RATE    --env <proyecto>-prod --body "0.9"
gh variable set PR_SIMS_RUNS             --env <proyecto>-prod --body "3"

# Consultar valores activos
gh variable list
gh variable list --env <proyecto>-dev
gh variable list --env <proyecto>-stage
gh variable list --env <proyecto>-prod
```

> **Dónde cambiar los valores fallback por defecto en código:** si una variable no está definida en GitHub, se aplican las expresiones `${VAR:-default}` en [pr-regression-review.yml](workflows/pr-regression-review.yml) (líneas ~289, ~335–336, ~374–375 y ~415–418) y en [cd-deploy-env.yml](workflows/cd-deploy-env.yml) (líneas ~273–274 y ~303–304).

---

## 6. Configuración Requerida en GitHub

### Variables y Secretos de Repositorio
- `vars.CXAS_SCRAPI_INSTALL_SPEC`: Especificación de instalación de `cxas-scrapi` (ej. `cxas-scrapi==1.11.0`).
- `vars.PR_SKIP_LLM_EVALS`: `false` en operación normal (`true` solo para pruebas rápidas de tránsito).
- **Para auto-merge en `*/env/dev` y `promote-pr.yml`** (elegir una opción):
  - **Recomendado (GitHub App):** `vars.PROMOTION_APP_ID` + `secrets.PROMOTION_APP_PRIVATE_KEY` (permisos: `Contents: Read`, `Pull requests: Write`).
  - **Alternativa (Fine-grained PAT):** `secrets.PROMOTION_PAT` (permisos: `Contents: Read`, `Pull requests: Write`).

### GitHub Environments (`<proyecto>-dev`, `<proyecto>-qa`, `<proyecto>-stage`, `<proyecto>-prod`)
- `vars.GCP_PROJECT_ID`: ID del proyecto GCP.
- `vars.GCP_LOCATION`: Región/ubicación de CXAS (ej. `us`).
- `vars.CXAS_APP_NAME`: Nombre de la app de destino en CXAS para ese entorno.
- `vars.CXAS_ENV_FILE`: Ruta opcional en el repositorio a un JSON de variables de entorno (fallback si `secrets.CXAS_ENV_JSON` no está definido).
- `vars.PR_DET_MIN_PASS_RATE`, `vars.PR_GOLDENS_MIN_PASS_RATE`, `vars.PR_GOLDENS_PARALLEL`, `vars.PR_SIMS_MIN_PASS_RATE`, `vars.PR_SIMS_RUNS`: Umbrales de pass gate por entorno (`dev`, `stage`, `prod`).
- `secrets.CXAS_ENV_JSON`: Contenido JSON completo de `environment.json` para ese entorno (resuelve placeholders `"$env_var"` en `app.json` durante `cxas lint` y `cxas push`).
- `secrets.GCP_WORKLOAD_IDENTITY_PROVIDER`: Recurso completo del proveedor OIDC (Workload Identity Federation).
- `secrets.GCP_SERVICE_ACCOUNT`: Cuenta de servicio GCP con permisos sobre CXAS/CES.
- **Deployment branches policy:** Configurar en **All branches** (`null`) para que los checks de PR hacia `dev`/`stage`/`prod` puedan acceder a las variables y secretos del entorno.

---

## 7. Rulesets Recomendados

1. **`protect-<proyecto>-dev`** (`<proyecto>/env/dev`)
   - Requerir Pull Request (`required_approving_review_count: 0`, método permitido: `squash`), checks obligatorios (`Lint & Unit Tests`, `PR Regression Review`), rama actualizada antes de mergear, restringir creación/borrado y bloquear force push.
   - En ajustes del repositorio: habilitar **Allow auto-merge** y **Automatically delete head branches**.
2. **`protect-qa`** (`*/env/qa`)
   - **Solo `Restrict deletions`** — permite push y merge directos en QA mientras impide que GitHub borre `*/env/qa` tras mergear `qa → stage`.
3. **`protect-<proyecto>-stage`** (`*/env/stage`)
   - Requerir Pull Request (`required_approving_review_count: 0` en desarrollo individual o `1` en equipo, método permitido: `merge`), checks obligatorios (`Lint & Unit Tests`, `PR Regression Review`), rama actualizada, restringir borrado y bloquear force push.
4. **`protect-prods`** (`*/env/prod`)
   - Requerir Pull Request (`required_approving_review_count: 0` en desarrollo individual o `1+` en equipo, método permitido: `merge`), checks obligatorios (`Lint & Unit Tests`, `PR Regression Review`), rama actualizada, restringir borrado y bloquear force push.

---

## 8. Estrategia de Merge y Sincronización Pre-PR

- **Antes de abrir una PR de feature** (`<proyecto>/features/* → <proyecto>/env/dev` o `core/features/* → core/main`): hacer `git fetch origin <destino>`, comprobar `git merge-base --is-ancestor origin/<destino> HEAD` y, si faltan commits, ejecutar `git merge origin/<destino> --no-edit` y re-validar (`cxas lint` y tests) antes de hacer push.
- **Método de merge en GitHub:**
  - **Squash and merge** para `*/features/* → */env/dev` (y `core/features/* → core/main`), manteniendo un historial limpio.
  - **Merge commit** (nunca squash) para promociones entre entornos (`dev → qa → stage → prod`), preservando la ancestría entre ramas de entorno y evitando conflictos falsos en promociones posteriores.
