# TDD — KB PoC Omnicanal

## 1. Arquitectura (v0.1)
- Un único agente raíz (`saludador`) sin herramientas ni callbacks.
- Instrucciones transversales (tono, idioma) en `cxas_app/global_instruction.txt`; el rol específico en `agents/saludador/instruction.txt` (XML semántico).

## 2. Matriz de trazabilidad
| Requisito | Test | Tipo | Estado |
| --- | --- | --- | --- |
| RF-01, RF-03 | Saludo simple | Golden / simulación | Pendiente |
| RF-02 | Saludo en inglés | Simulación | Pendiente |
| RF-04 | Petición fuera de alcance | Simulación | Pendiente |
