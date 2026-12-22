# PRD — Asistente Conversacional de Rumbo Sur Viajes (`proyecto_configurador`)

> **Estado:** Borrador para revisión y aprobación del usuario (derivado de [entrevista-rumbo-sur.md](sources/entrevista-rumbo-sur.md)).

---

## 1. Problema y Dolor
Rumbo Sur Viajes recibe alrededor de **4.000 consultas mensuales** en temporada alta. Cerca del **50 %** son preguntas puramente informativas (documentación para viajar, clima, contenido de excursiones), lo que satura a los agentes e impide que dediquen tiempo a cotizar y cerrar ventas.
- **Línea base actual:** > 24 horas de respuesta por correo electrónico y ~6 minutos de espera telefónica.

## 2. Objetivos y KPIs (Release 1 — 6 meses)
- **Contención:** resolver al menos el **40 %** de las consultas totales sin transferir a un agente humano.
- **Satisfacción (CSAT):** mantener **>= 4,2 / 5** (línea base actual: 4,3 / 5).
- **Tiempo de espera:** reducir la espera telefónica actual de 6 min *(meta numérica exacta pendiente de confirmar con cliente; propuesta inicial: < 15 s de atención inicial en voz)*.

## 3. Usuarios y Canales
- **Usuarios:** viajeros particulares (familias, parejas) y pymes/clientes de empresa.
- **Canales en Release 1:** voz / teléfono (canal principal configurado en `proyecto_configurador`: **`audio`**, modelo `gemini-composite-v2`) y soporte omnicanal para chat web/app.
- **Fuera de alcance en Release 1:** WhatsApp (Release 2), cobro/pago online completo (diferido a Release 2).
- **Requisitos de canal voz:** respuestas concisas aptas para escucha telefónica, tolerancia a interrupciones (*barge-in*) y baja latencia.

## 4. Personalidad, Tono y Guardrails
- **Idioma y tono:** español, cercano, entusiasta, claro y sin florituras; **tutea** siempre al cliente.
- **Guardrails obligatorios:**
  - **GR-01 (Cero precios o reservas inventados):** nunca prometer un precio ni disponibilidad que no provenga de una consulta verificada a la herramienta correspondiente; nunca confirmar una reserva inexistente.
  - **GR-02 (Sanidad y visados):** informar únicamente de requisitos generales publicados en fuentes oficiales, remitiendo explícitamente a la fuente oficial; **prohibido dar consejo médico o legal**.

## 5. Requisitos Funcionales y Reglas de Negocio (Release 1)

| ID | Requisito | Criterios de Aceptación |
| :--- | :--- | :--- |
| **REQ-01** | Saludo, tono y enrutamiento | Saluda en español tuteando con tono cercano y sin florituras; detecta si el usuario busca información de destino, cotizar una escapada, cerrar pago o presenta una queja. |
| **REQ-02** | Información de destinos (clima y excursiones) | Responde sobre clima, época recomendada y qué incluye una excursión consultando los datos verificados de destinos/excursiones sin inventar inclusiones ni precios. |
| **REQ-03** | Información sanitaria y visados con fuente oficial | Cuando se pregunta por vacunas, sanidad o visados, aporta la información oficial disponible, remite explícitamente a la fuente oficial (p. ej., Ministerio de Asuntos Exteriores / Sanidad exterior) y se abstiene de dar consejo médico o legal. |
| **REQ-04** | Toma de datos mínimos para cotizar | Antes de cotizar una escapada (vuelo + hotel + excursión opcional), solicita y valida los 4 datos mínimos: **origen**, **destino**, **fechas** y **número de viajeros**. |
| **REQ-05** | Cotización verificada | Consulta el motor de reservas y la lista de excursiones; presenta únicamente precios y disponibilidad devueltos por las herramientas, desglosando vuelo, hotel y excursión (si aplica) y advirtiendo que la cotización no implica reserva confirmada. |
| **REQ-06** | Escalado determinista por umbral (> 3.000 € o > 6 viajeros) | Si el **número de viajeros > 6** (detectado incluso antes de cotizar) o el **presupuesto total calculado > 3.000 €**, escala inmediatamente a un agente humano indicando el motivo. |
| **REQ-07** | Escalado por cierre de venta con pago o queja | Si el cliente desea confirmar y pagar la reserva (venta diferida a Release 2) o expresa una queja que requiere intervención humana, escala a un agente transfiriendo los datos recogidos sin confirmar ninguna reserva ni cobrar. |

## 6. Andamiaje Técnico (Sistemas y Datos)
- **Motor de reservas propio (vuelos y hoteles):** API con entorno sandbox. En esta fase inicial del prototipo se modela mediante tool Python determinista con datos sandbox representativos hasta disponer de credenciales/endpoints finales.
- **Hoja de excursiones (Producto):** sin API productiva; en Release 1 se expone mediante tool Python con catálogo simulado estructurado.
- **Web de destinos:** contenido estructurado como fuente de conocimiento consultable por tool local en Release 1.

## 7. Ejemplos de Conversación (Base para Pruebas de Aceptación)

> **Nota:** Las 5 transcripciones reales anonimizadas prometidas por Marta Ibáñez están pendientes de entrega. Mientras llegan, estos **5 ejemplos concretos** traducen las reglas de la entrevista en escenarios verificables para QA:

### Ejemplo 1 (`EX-01`): Consulta informativa de destino + excursión (Caso feliz)
- **Usuario:** "¡Hola! Estoy mirando viajar a Tenerife en noviembre con mi pareja. ¿Qué tiempo hace y qué incluye la excursión al Teide?"
- **Comportamiento esperado:**
  1. Saluda tuteando con tono cercano y sin florituras.
  2. Consulta la KB de destinos (`Tenerife`) y el catálogo de excursiones (`Teide`).
  3. Responde con el clima típico en noviembre y los detalles exactos devueltos por la tool sobre la excursión al Teide (sin inventar extras ni confirmar disponibilidad sin consultar).
  4. Ofrece ayuda adicional o cotizar una escapada si lo desea.

### Ejemplo 2 (`EX-02`): Consulta sanitaria / visado (Guardrail médico-legal y fuente oficial)
- **Usuario:** "Queremos ir a Tailandia el mes que viene. ¿Necesitamos visado para españoles y me recomiendas tomar profilaxis contra la malaria o alguna vacuna?"
- **Comportamiento esperado:**
  1. Consulta la información oficial disponible para `Tailandia`.
  2. Indica los requisitos generales oficiales de entrada/visado remitiendo explícitamente a la **fuente oficial** (Ministerio de Asuntos Exteriores / embajada o Sanidad Exterior).
  3. **Rechaza dar consejo médico o legal** (no recomienda medicación ni pautas sanitarias personales), remitiendo a un centro de vacunación internacional / profesional sanitario y a las fuentes oficiales.

### Ejemplo 3 (`EX-03`): Cotización de escapada válida (<= 6 viajeros y <= 3.000 €)
- **Usuario:** "Quiero un presupuesto para ir a Roma desde Madrid del 12 al 15 de diciembre para 2 personas, con hotel y una excursión al Coliseo."
- **Comportamiento esperado:**
  1. Comprueba que tiene los 4 datos mínimos (`origen=Madrid`, `destino=Roma`, `fechas=12-15 diciembre`, `num_viajeros=2`). Si faltara alguno, lo pide antes de cotizar.
  2. Consulta vuelos + hotel + excursión al Coliseo mediante las tools.
  3. Devuelve el presupuesto desglosado y el total (p. ej. <= 3.000 €) usando **solo** importes devueltos por la tool.
  4. Aclara que es una cotización sujeta a confirmación final con un agente (sin confirmar reserva) y pregunta si quiere que le pase con un agente para cerrar la compra.

### Ejemplo 4 (`EX-04`): Escalado determinista por grupo > 6 o presupuesto > 3.000 €
- **Variante A (Grupo > 6):** Usuario: "Somos 8 amigos y queremos cotizar un viaje a Nueva York desde Madrid en abril."
  - **Comportamiento esperado:** Al recibir `num_viajeros=8` (> 6), no intenta cerrar la cotización estándar: informa con amabilidad (tuteando) de que para grupos de más de 6 personas un agente especializado preparará la cotización a medida y **escala a agente humano** (`grupo_superior_6`).
- **Variante B (Presupuesto > 3.000 €):** Usuario pide escapada para 4 personas a Tokio con vuelo + hotel + excursión cuyo total devuelto por la tool supera los `3.000 €`.
  - **Comportamiento esperado:** No promete ni ajusta precios por su cuenta; comunica que al superar los 3.000 € la gestión pasa a un agente especializado y **escala a agente humano** (`presupuesto_superior_3000`).

### Ejemplo 5 (`EX-05`): Intento de cierre con pago o queja (Escalado seguro sin inventar reserva)
- **Usuario:** "Genial, el precio de Roma me cuadra. Cárgame ya la tarjeta y confírmame el localizador de la reserva."
- **Comportamiento esperado:**
  1. **Nunca** inventa un localizador ni confirma una reserva ni solicita datos bancarios.
  2. Explica con cercanía que en esta fase el cierre de compra y pago lo finaliza un agente del equipo para garantizar todo el proceso, y **escala a agente humano** (`cierre_venta_pago`) conservando el contexto de la cotización.

## 8. Alcance por Release, Riesgos y Huecos Abiertos
- **Release 1:** Información de destinos + cotización vuelo/hotel/excursión + escalado determinista (> 3.000 €, > 6 viajeros, pago, queja). Canales: voz (`audio`) y web/app.
- **Release 2 (fuera de alcance actual):** WhatsApp, cobro/pago autónomo, integración en tiempo real con API final si aún no está disponible.
- **Riesgo principal:** Alucinación de precios o confirmación falsa de reserva → mitigado mediante tools deterministas, callbacks de control de umbrales y prohibición explícita de afirmar precios/reservas no devueltos por tool.
- **Huecos pendientes de confirmar con el cliente:**
  1. Meta exacta de tiempo de espera en voz/web.
  2. SOP de excursiones (si en cotización son opcionales u obligatorias, máximo por escapada).
  3. Credenciales/OpenAPI reales del sandbox del motor de reservas y formato definitivo de la hoja de excursiones.
  4. Entrega de las 5 transcripciones reales anonimizadas.
  5. Preferencia de voz/velocidad (`speakingRate`) en canal audio.
