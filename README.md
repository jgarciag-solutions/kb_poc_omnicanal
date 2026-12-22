# Aplicación Conversacional en CXAS

Este repositorio aloja el código, la configuración declarativa, las evaluaciones y la automatización de despliegue de una aplicación conversacional desarrollada sobre **Google CXAS (Customer Experience Agent Studio / GECX)** mediante `cxas-scrapi`.

> **Nota para nuevas ramas de proyecto:** `core/main` actúa como base común reutilizable. En cada rama de aplicación (`<proyecto>/main` y sus entornos `<proyecto>/env/*`), sustituye los datos y enlaces de la sección **Especificación de la Aplicación** para apuntar al PRD, TDD y personalizaciones concretas de ese proyecto.

---

## Especificación de la Aplicación (PRD y TDD)

Cada aplicación CXAS desarrollada a partir de esta base define su alcance funcional, reglas de negocio, arquitectura técnica y criterios de aceptación en sus propios documentos dentro de su carpeta de proyecto (`<directorio_app>/`):

- **PRD (Product Requirements Document):** `<directorio_app>/prd.md` *(reemplazar en la rama de la aplicación por el enlace directo a su PRD, por ejemplo `[PRD de la aplicación](cxas-roadshow-calima/prd.md)`)*
- **TDD (Technical Design Document):** `<directorio_app>/tdd.md` *(arquitectura de agentes, herramientas, callbacks y matriz de trazabilidad de tests)*

---

## Convención de Ramas, Versionado y Pipeline de CI/CD

Este proyecto sigue una convención de ramas multi-entorno (`dev`, `qa`, `stage`, `prod`), un esquema estándar de versionado automático (**SemVer 2.0.0** derivado de **Conventional Commits** con tags Git por proyecto en `prod`) y un pipeline de CI/CD en GitHub Actions que automatiza validación estática (`cxas lint`), tests unitarios/deterministas, evaluaciones de regresión en apps efímeras de plataforma (goldens en batch y simulaciones) y despliegues versionados por entorno.

La convención y el pipeline están diseñados para reutilizarse en futuros proyectos CXAS, permitiendo al mismo tiempo que cada aplicación introduzca sus propios ajustes (umbrales de pass gate, entornos, rulesets o workflows adicionales):

- **Guía base de Convención de Ramas, Versionado y Pipeline de CI/CD:** [.github/README.md](.github/README.md)
- **Adaptaciones de convenciones y CI/CD propias del proyecto (opcional):** `<directorio_app>/CI_CD.md` *(si este proyecto introduce cambios sobre la convención o el pipeline base, documéntalos aquí y enlázalos desde esta sección para mantener limpias las actualizaciones desde `core/main`)*
- **Mapa declarativo de ramas por proyecto:** [.github/project-branches.yml](.github/project-branches.yml)

---

## Estructura del Repositorio

```text
.
├── README.md                  # Vista general de la aplicación y enlaces clave (este archivo)
├── AGENTS.md                  # Guía de desarrollo asistido por agentes y políticas del workspace
├── .github/
│   ├── README.md              # Convención de ramas, rulesets, pass gates y pipeline de CI/CD
│   ├── project-branches.yml   # Mapeo de namespaces de ramas por proyecto
│   ├── workflows/             # Workflows de CI, revisión de regresión en PR, limpieza y CD
│   └── scripts/               # Scripts de ejecución en plataforma (goldens en batch y escenarios)
├── .agents/                   # Skills y definiciones de subagentes (developer, qa-validator)
└── <directorio_app>/          # Carpeta de la aplicación CXAS (prd.md, tdd.md, app.json, agents/, tools/, evals/)
```

---

## Puesta en Marcha Local

Requisitos: **Python 3.10+** y **[uv](https://docs.astral.sh/uv/getting-started/installation/)**.

```bash
# 1. Crear entorno virtual, instalar cxas-scrapi y configurar el proyecto activo
.agents/skills/cxas-agent-foundry/scripts/setup.sh

# 2. Ejecutar comandos CLI siempre mediante uv
uv run cxas lint --app-dir <directorio_app>
```

Para detalles sobre el flujo multi-agente (ATDD), skills disponibles y políticas obligatorias de ejecución de evaluaciones en plataforma, consulta [AGENTS.md](AGENTS.md).
