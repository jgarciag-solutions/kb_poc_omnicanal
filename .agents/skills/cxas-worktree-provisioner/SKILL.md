---
name: cxas-worktree-provisioner
description: >-
  Provision self-contained Git worktrees for agile agentic CXAS/GECX feature
  development (single feature or parallel multi-lane waves). Use whenever the
  user or a Supervisor Agent asks to create worktrees, spin up parallel feature
  branches/lanes, or prepare an isolated workspace with real local copies (never
  escaping symlinks) of `.venv`, `.active-project`, hidden agent/IDE configs,
  `environment.json`, isolated `gecx-config.json` + CXAS branch app, and an
  ephemeral gitignored `.worktree-instructions.md` ATDD task contract.
---

# CXAS Worktree Provisioner

Crea **worktrees Git completamente autónomos** listos para desarrollo agéntico ágil sin bloqueos de sandbox ni dependencias ocultas con otros worktrees.

## Principios Obligatorios

1. **Cero enlaces simbólicos externos:** `.venv/`, `.active-project`, `.agents/`, `.gemini/` (incluido `.gemini/agents/` si existe), `.claude/`, `.github/`, `.vscode/`, `.env`, `<app_dir>/environment.json` y `<app_dir>/gecx-config.json` se crean o copian **siempre como archivos y directorios reales** dentro del nuevo worktree. **Nunca** ejecutar `ln -s ../.venv .venv`. Los enlaces relativos trackeados que resuelven **dentro** del propio worktree (p. ej. `.claude/skills/<skill>` → `../../.agents/skills/<skill>`) sí están permitidos; la auditoría rechaza cualquier enlace bajo `.agents/` o `.claude/` cuyo destino salga del worktree.
2. **Entorno Python real y aislado:** el script crea un `.venv/` propio dentro del worktree replicando los paquetes instalados desde la caché local de `uv` (modo `--offline` primero para velocidad, con fallback online).
3. **Aislamiento de plataforma CXAS:** cada worktree de aplicación lleva su propio `<app_dir>/gecx-config.json` (gitignored) apuntando a una **branch app aislada** (`uv run cxas branch`, respetando el prefijo del proyecto, p. ej. `cxas-roadshow-<proj>-<slug>`). Nunca hereda el `deployed_app_id` de `dev` ni de `main`.
4. **Fichero de instrucciones único y efímero (`.worktree-instructions.md`):** todo worktree incluye un único fichero gitignored `.worktree-instructions.md` en su raíz (así ningún worktree hereda TODOs antiguos de otras ramas ni ensucia `dev`/`prod`) con propósito, archivos propios, archivos prohibidos (anti-conflicto en paralelo), referencias a `prd.md`/`tdd.md` (sin duplicarlos) y checklist ATDD **sin placeholders vacíos**.

---

## Procedimiento Paso a Paso (Agente Supervisor)

### 1. Planificar rama(s), alcance y aislamiento anti-conflicto
Antes de crear uno o varios worktrees:
- Confirma la convención de rama:
  - Feature de aplicación: `<proyecto>/features/<slug>` (base: `origin/<proyecto>/env/dev`).
  - Fix de aplicación: `<proyecto>/fixes/<slug>` (base: `origin/<proyecto>/env/dev` o `origin/<proyecto>/env/qa`).
  - Tooling/skills compartidos: `core/features/<slug>` (base: `origin/core/main`).
- Si vas a lanzar **múltiples worktrees en paralelo (ola/carriles)**, reparte explícitamente **archivos propios** y **archivos prohibidos** entre carriles para evitar conflictos al mergear hacia `<proyecto>/env/dev`.

### 2. Ejecutar el script de aprovisionamiento
Ejecuta [create_worktree.py](./scripts/create_worktree.py) pasando el máximo contexto posible:

```bash
python3 .agents/skills/cxas-worktree-provisioner/scripts/create_worktree.py \
  --fetch \
  --branch calima/features/uc2-devoluciones \
  --base origin/calima/env/dev \
  --title "UC2 · Flujo de devoluciones" \
  --purpose "Implementar subagente de devoluciones con validación de plazo de 30 días y confirmación explícita antes de escritura." \
  --owned-files "cxas_app/agents/devoluciones_agent/*" \
  --owned-files "evals/unit_tests/test_devoluciones.py" \
  --forbidden-files "cxas_app/agents/root_agent/*" \
  --forbidden-files "cxas_app/app.json" \
  --prd-refs "cxas-roadshow-calima/prd.md (REQ-04, POL-DEV-01..05)" \
  --tdd-refs "cxas-roadshow-calima/tdd.md (Sección 4.2 Devoluciones)"
```

Flags útiles:
- `--config-source <ruta>`: fuerza el workspace desde el que se copian `environment.json`, `gecx-config.json`, `.env` y `.venv` (por defecto busca el workspace actual y los worktrees hermanos `<proyecto>/main` y `<proyecto>/env/dev`).
- `--instructions-from <archivo.md>`: copia un brief/TODO ya redactado por el Supervisor como fichero de instrucciones del worktree en lugar de usar [worktree-instructions-template.md](./resources/worktree-instructions-template.md).
- `--instructions-file <ruta_relativa>`: personaliza la ruta del fichero de instrucciones dentro del worktree.
- `--skip-cxas-branch`: omite la llamada a `cxas branch` (útil en ramas `core/features/*` o trabajo offline; sigue escribiendo un `gecx-config.json` seguro con `deployed_app_id: ""`).
- `--cxas-app-id <uuid>`: reutiliza una branch app CXAS ya creada.
- `--json`: devuelve un resumen estructurado en JSON para orquestación multi-worktree.

### 3. Completar y revisar el fichero de instrucciones
Abre el fichero generado (`<worktree>/.worktree-instructions.md`) y verifica que:
- **No quede ningún texto `COMPLETAR`** ni placeholders genéricos.
- Incluya punteros exactos al `prd.md` / `tdd.md` (sin duplicar especificaciones permanentes en el fichero temporal), escenarios de aceptación esperados y criterios de *Definition of Done*.
- Si creaste varios carriles paralelos, cada carril liste en **Prohibido editar** los archivos asignados a los demás carriles.

### 4. Validar la auditoría automática
Confirma que el script devolvió `Audit: PASS` (`symlinks=0`, `venv_ok=True`, `tracked_secrets=0`) y, si quieres una comprobación adicional dentro del nuevo worktree:

```bash
cd <ruta_worktree>
uv run cxas --help >/dev/null && uv run pytest --version && git status --short
```

---

## Ejemplo: Lanzar Múltiples Worktrees Paralelos (Ola)

1. Redacta un brief por carril (o prepara los flags `--owned-files` / `--forbidden-files` disjuntos).
2. Invoca `create_worktree.py` una vez por cada carril (puedes omitir `--fetch` tras la primera invocación).
3. Entrega al usuario (o abre) cada worktree indicando:
   - Ruta del worktree y rama.
   - Nombre e ID de su app CXAS aislada.
   - Ruta del fichero de instrucciones (`.worktree-instructions.md`) listo para arrancar el ciclo ATDD (`qa-validator` Mode 1 → `developer` → `qa-validator` Mode 2).

---

## Limpieza tras Mergear la PR

Cuando la PR del worktree se haya mergeado en `<proyecto>/env/dev` (o `core/main`):

```bash
# 1. Eliminar la branch app aislada en CXAS (leer app_name / deployed_app_id de gecx-config.json)
uv run cxas delete <app_resource_or_name> --project-id <gcp_project_id> --location <location>

# 2. Eliminar el worktree y la rama local
git worktree remove <ruta_worktree>
git branch -D <rama_feature>
git worktree prune
```
