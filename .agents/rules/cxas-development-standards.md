# Estándares Transversales de Desarrollo CXAS

Estas normas son **obligatorias para todos los desarrollos futuros** en el repositorio (en cualquier rama, worktree, ola o agente/subagente de desarrollo y QA):

1. **Instrucciones generales en Global Instructions (`Global Settings > Advanced > Global instructions`):**
   - Toda instrucción transversal aplicable a todos los agentes (identidad y tono de marca, reglas de formato de canal como WhatsApp/enlaces clicables, idioma y política multilingüe, aviso legal de privacidad/IA, guardrails de seguridad y veracidad, escalados globales a humano y reglas secuenciales de herramientas/cierre de sesión) **debe ubicarse en `cxas_app/global_instruction.txt`**, referenciado desde `cxas_app/app.json` mediante `"globalInstruction": "global_instruction.txt"`.
   - **No duplicar** instrucciones generales dentro de `agents/<agente>/instruction.txt`: cada agente debe contener únicamente su rol específico, enrutamiento/herramientas propias y reglas particulares de su caso de uso.

2. **Descripción obligatoria en toda tool y todo subagente nuevo:**
   - Todo **subagente nuevo** (`cxas_app/agents/<subagente>/<subagente>.json`) debe especificar explícitamente su campo `"description"` explicando con claridad su responsabilidad y cuándo delegar en él.
   - Toda **tool o toolset nuevo** (`cxas_app/tools/<tool>/<tool>.json` o `cxas_app/toolsets/`) debe tener especificada su descripción:
     - En `ClientFunction`, `GoogleSearchTool`, `DataStoreTool`, `OpenApiToolset` u otros esquemas con campo `"description"` en JSON: rellenar siempre `"description"` en el JSON de definición.
     - En `PythonFunction` (donde CXAS extrae automáticamente la descripción desde el código): la función Python principal debe incluir un **docstring claro** que describa qué hace la herramienta, cuándo debe invocarse, sus argumentos (`Args:`) y lo que devuelve (`Returns:`).

3. **Comentarios y docstrings en todo el código generado (incluidas funciones privadas):**
   - Todo código Python/backend/callback/test generado o modificado debe incluir **docstrings o comentarios explicativos en absolutamente todas las funciones, métodos y clases, incluidas las funciones privadas** (`_nombre_funcion`).
   - Dentro de las funciones, cada bloque lógico no trivial (validación de entrada, cálculos de negocio/fechas, enmascarado de PII, idempotencia, mutación de estado, manejo de errores/fallbacks) debe llevar un **comentario conciso** que explique qué hace esa parte del código y su propósito.
   - Durante la auditoría de **QA Post-Dev (`qa-validator` Mode 2)** se debe verificar el cumplimiento de todos estos estándares antes de emitir `PASS`.

4. **Formato XML semántico en prompts (`instruction.txt` y `global_instruction.txt`) y separación limpia Prompt vs. Código:**
   - Todo `cxas_app/agents/<agente>/instruction.txt` y `cxas_app/global_instruction.txt` nuevo o refactorizado debe redactarse con un **formato limpio y bien formado basado en XML semántico** (evitando texto plano huérfano fuera de etiquetas o encabezados Markdown `#` mezclados sin jerarquía).
   - Como estructura de referencia recomendada, envolver el prompt en `<instructions>...</instructions>` (o `<global_instructions>...</global_instructions>`) y separar responsabilidades en bloques XML claros y reutilizables: `<role>`, `<persona>`, `<verbatim_copy>` con `<template name="...">...</template>`, `<constraints>` con `<constraint name="...">...</constraint>` y `<taskflow>` con `<subtask id="...">` y `<step id="...">`. Esta taxonomía es **extensible** manteniendo un máximo de 2–3 niveles de anidación y reservando `<user_data>` **exclusivamente** para contenido externo no confiable (nunca para instrucciones del sistema).
   - **No fragmentar ni duplicar redacción de prompts dentro de callbacks Python:** mantener la redacción y el flujo conversacional en `instruction.txt` como única fuente de verdad legible. Reservar el código Python para lógica de estado/datos (`before_agent_callback` solo para inyectar hechos/variables de estado limpias si aplica), recuperación estructurada en tools (`agent_action`) y guardas deterministas en `after_model_callback`. Solo inyectar bloques dinámicos de instrucciones (`<dynamic_instructions>`) en agentes muy extensos donde un flujo monolítico degrade la precisión.

5. **Data Facade Pattern y recuperación determinista en tools:**
   - Filtrar campos técnicos, IDs internos o metadatos innecesarios de las respuestas de backend antes de pasarlos al LLM (en el wrapper de la tool o en `after_tool_callback`).
   - Capturar errores/excepciones en tools y devolver un campo estructurado `agent_action` con la instrucción de recuperación esperada para el agente.

6. **Cobertura completa de Guardarrailes en CXAS:**
   - Combinar guardarrailes nativos según el tipo de riesgo: `REGEXP_MATCH` blocklist para datos sensibles (tarjetas, SSN/DNI/IBAN), `prompt_guard` / Model Armor contra inyecciones/jailbreaks, filtro **Safety (RAI)** (`Balanced` o `Strict`) para contenido tóxico/ofensivo y **Rules (LLM Policy)** o validaciones deterministas en callbacks para políticas críticas.

7. **Buenas prácticas en OpenAPI Toolsets y Evaluaciones:**
   - En `OpenApiToolset`, podar especificaciones extensas a los endpoints estrictamente necesarios (5–10) e inyectar cabeceras de sesión automáticamente mediante `x-ces-session-context`.
   - En evaluaciones (`goldens` / `simulations`), priorizar `tool_expectations` (herramientas, parámetros y secuencia) frente a aserciones rígidas de redacción literal, e incluir pruebas de inyección de fallos (errores `4xx`/`5xx` y timeouts).

8. **Prohibición de acrónimos internos en descripciones y documentación:**
   - **No usar** códigos internos de casos de uso, requisitos o escenarios (`UC1`, `REQ-05`, `POL-ID-01`, `T01`, `E06`) en el campo `"description"` de agentes/subagentes, tools/toolsets, docstrings, prompts ni READMEs. Usar siempre lenguaje natural claro del dominio.

9. **`OpenApiToolset` único con conmutación Mock ↔ API real:**
   - En proyectos que contemplen backend HTTP para `qa`/`stage`/`prod`, modelar las herramientas de negocio desde el inicio como **`OpenApiToolset`** usando `ToolFakeConfig` (`fake_tool_call`) para desarrollar y estabilizar en modo mock, conmutando a la API real por entorno (`"$env_var"` en `environment.json`) sin modificar agentes ni contratos.

10. **Tabla de Roleplays en el PRD:**
    - Todo `prd.md` debe incluir una sección de **Roleplays** con una tabla de referencia rápida (caso, contexto/datos de prueba, mensaje de entrada y resultado esperado) para agilizar pruebas manuales y demos.
