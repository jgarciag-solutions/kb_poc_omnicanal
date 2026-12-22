# Guía de Flujo de Trabajo — Proyecto Kutxabank

Este documento explica la estructura de ramas, los entornos de despliegue y el pipeline de promoción para desarrollar agentes CXAS en el proyecto **Kutxabank**.

---

## Estructura de Ramas

Para el proyecto `kutxabank` tienes **6 tipos de ramas**:

### 1. **`kutxabank/main`** (Referencia)
- **Qué es:** la rama base, línea de vida del proyecto.
- **Para qué sirve:** guardar el estado "oficial" de la aplicación, sin ser desplegable automáticamente.
- **Quién hace push:** solo después de que un feature/fix pasa QA, se cierra la PR y se mergea desde `env/dev`.
- **Deployment:** No se despliega directamente.

### 2. **`kutxabank/features/**`** (Desarrollo)
- **Qué es:** ramas aisladas de nuevas funcionalidades.
- **Para qué sirve:** desarrollar un agente, una herramienta, un eval, todo sin afectar `main`.
- **Quién hace push:** el developer (tú).
- **Destino:** cuando terminas, abres una PR hacia `kutxabank/env/dev` para validación.
- **Ejemplo:** `kutxabank/features/saludador`

### 3. **`kutxabank/fixes/**`** (Correcciones rápidas)
- **Qué es:** branches para bugs urgentes.
- **Para qué sirve:** corregir algo en `qa` o `stage` sin esperar el flujo normal de features.
- **Destino:** PR hacia `env/dev` o `env/qa` según prioridad.
- **Ejemplo:** `kutxabank/fixes/arreglar-saludo-ingles`

---

## El Pipeline de Promoción (Entornos)

Estos 4 se despliegan automáticamente en CXAS cuando hacen push y fluyen así:

```
dev (testing local) → qa (pruebas) → stage (preproducción) → prod (vivo)
```

### 4. **`kutxabank/env/dev`** (Desarrollo desplegable)
- **Qué es:** la rama de trabajo diaria.
- **Deployment:** sí, automático (`cxas push --create-version --overwrite`).
- **Checks:** `cxas lint` + `pytest` + tests deterministas + goldens + simulaciones.
- **Features que llegan aquí:** PRs desde `features/**` o `fixes/**` → se validan → si pasan, auto-merge (squash).
- **Siguiente paso:** cuando todo está estable, se promueve a `qa` vía PR.
- **GitHub Environment:** `kutxabank-dev`

### 5. **`kutxabank/env/qa`** (Pruebas)
- **Qué es:** entorno de QA testers; sin checks estrictos.
- **Deployment:** sí, automático.
- **Checks:** mínimos (permite cambios ágiles sin bloqueos).
- **Quién merguea aquí:** tú, manualmente desde `dev` cuando QA da el OK.
- **Siguiente paso:** cuando QA certifica que todo funciona, pasa a `stage`.
- **GitHub Environment:** `kutxabank-qa`

### 6. **`kutxabank/env/stage`** (Pre-producción)
- **Qué es:** "producción de verdad" pero sin tráfico real.
- **Deployment:** sí, automático.
- **Checks:** estrictos (`cxas lint` + 100% tests deterministas + goldens + sims con 3 runs).
- **Quién merguea aquí:** PR desde `qa`, con aprobación.
- **Siguiente paso:** cuando todo está validado, pasa a `prod`.
- **GitHub Environment:** `kutxabank-stage`

### 7. **`kutxabank/env/prod`** (Producción)
- **Qué es:** lo que ven los usuarios finales.
- **Deployment:** sí, automático (con versión inmutable).
- **Checks:** estrictísimos (antes de hacer push, todo debe estar al 100%).
- **Quién merguea aquí:** PR desde `stage`, con aprobación.
- **Siguiente paso:** fin del pipeline. Ahí vive hasta que hay un nuevo feature.
- **GitHub Environment:** `kutxabank-prod`

---

## Flujo Típico de Desarrollo (versión corta)

```
1. Creo rama: 
   git checkout -b kutxabank/features/saludador

2. Codifico el agente saludador

3. Push & PR → kutxabank/env/dev
   git push -u origin kutxabank/features/saludador
   # Abre PR en GitHub

4. Pasan los checks → auto-merge
   Los workflows de CI pasan al 100%

5. QA prueba en dev, da OK

6. PR dev → qa
   git checkout kutxabank/env/qa
   git merge origin/kutxabank/env/dev

7. QA prueba en qa, da OK

8. PR qa → stage
   git checkout kutxabank/env/stage
   git merge origin/kutxabank/env/qa

9. Stage prueba en prod-like, da OK

10. PR stage → prod
    git checkout kutxabank/env/prod
    git merge origin/kutxabank/env/stage

11. ¡Vivo! Los usuarios usan el agente.
```

---

## Back-merges (Automatizados)

Cuando hay hotfixes o cambios urgentes en un entorno superior, automáticamente regresan hacia abajo:

| De | Hacia |
| --- | --- |
| `kutxabank/env/prod` | `kutxabank/env/stage` |
| `kutxabank/env/stage` | `kutxabank/env/qa` |
| `kutxabank/env/qa` | `kutxabank/env/dev` |

Esto asegura que todos los entornos inferiores tengan los cambios críticos.

---

## Promoción Automática (Workflow `promote-pr.yml`)

Puedes usar el workflow manual `promote-pr.yml` para abrir PRs de promoción automáticamente:

```bash
# Opción 1: Desde la UI de GitHub Actions
# Settings → Actions → promote-pr.yml → Run workflow

# Opción 2: Con gh CLI (si lo prefieres)
gh workflow run promote-pr.yml \
  -f source_branch=kutxabank/env/dev \
  -f target_branch=kutxabank/env/qa
```

---

## Resumen Rápido de Responsibilities

| Rama | ¿Despliega? | Checks | Auto-merge? | Siguiente |
| --- | --- | --- | --- | --- |
| `main` | No | — | — | Ref. oficial |
| `features/**` | No | — | — | PR → `env/dev` |
| `fixes/**` | No | — | — | PR → `env/dev` o `env/qa` |
| `env/dev` | Sí | Estrictos | Sí (squash) | PR → `env/qa` |
| `env/qa` | Sí | Mínimos | Manual | PR → `env/stage` |
| `env/stage` | Sí | Estrictos | Manual | PR → `env/prod` |
| `env/prod` | Sí | Estrictísimos | Manual | Vivo |

---

## Versioning (SemVer 2.0.0)

La versión se calcula automáticamente desde el último tag `kutxabank/vX.Y.Z` y los **Conventional Commits** posteriores:

| Commit | Bump |
| --- | --- |
| `feat:` o `feat(scope):` | MINOR (`0.1.0` → `0.2.0`) |
| `fix:`, `perf:`, `refactor:` | PATCH (`0.1.0` → `0.1.1`) |
| `feat!:` o `BREAKING CHANGE:` | MAJOR (`0.1.0` → `1.0.0`) |

**Ejemplo:** un PR con título `feat(saludador): agregar saludo multiidioma` que se mergea a `dev` creará automáticamente versión `v0.2.0-dev.a3f9c12` en CXAS.

---

## Próximos Pasos

1. **Crear feature branch:** `git checkout -b kutxabank/features/saludador`
2. **Crear `cxas_app/`:** agente, global_instruction, app.json
3. **Crear tests:** goldens, simulations en `kb-poc-omnicanal/evals/`
4. **Push & validar:** PR hacia `env/dev`
5. **Iterar con QA:** Mode 1 (acceptance tests) → developer (implementación) → Mode 2 Full (auditoría)
