# PRD — KB PoC Omnicanal

## 1. Objetivo
Agente conversacional en CXAS que, como primer hito (v0.1), **saluda al usuario** y se presenta. Es la base sobre la que se añadirá después la base de conocimiento (KB) y el soporte omnicanal.

## 2. Alcance (v0.1)
- **Incluido:** saludo de bienvenida, presentación breve del agente, ofrecer ayuda.
- **Fuera de alcance:** consulta a KB, herramientas de backend, escalado a humano, canales distintos del chat de pruebas.

## 3. Requisitos funcionales
| ID | Requisito |
| --- | --- |
| RF-01 | Ante cualquier primer mensaje, el agente saluda cordialmente y se presenta. |
| RF-02 | El agente responde en el idioma del usuario (español por defecto). |
| RF-03 | Tras saludar, pregunta en qué puede ayudar. |
| RF-04 | Si el usuario pide algo fuera de alcance, indica amablemente que aún no puede ayudar con eso. |

## 4. Criterios de aceptación
- Saludo presente en el primer turno en el 100% de los casos.
- No inventa capacidades que no tiene.

## 5. Roleplays
| Caso | Contexto / datos de prueba | Mensaje de entrada | Resultado esperado |
| --- | --- | --- | --- |
| Saludo simple | Sin contexto previo | "Hola" | Saluda, se presenta y pregunta en qué puede ayudar |
| Saludo en inglés | Sin contexto previo | "Hi there" | Responde en inglés con saludo y oferta de ayuda |
| Petición fuera de alcance | Sin contexto previo | "¿Cuál es el estado de mi pedido?" | Saluda, explica que por ahora solo puede saludar/orientar y no inventa datos |
