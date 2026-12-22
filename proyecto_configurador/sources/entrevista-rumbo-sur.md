# Fuente: Entrevista de descubrimiento — Rumbo Sur Viajes

- **Cliente:** Marta Ibáñez, directora de experiencia de cliente de Rumbo Sur Viajes
- **Integrador:** Daniel Ortega, consultor de soluciones de Ayesa Digital
- **Situación:** Primera sesión de descubrimiento tras firmar el alcance general del proyecto
- **Fecha del guion:** 2026-11-16

## Resumen estructurado de bloques de la entrevista

1. **Problema y dolor:** ~4.000 consultas al mes en temporada alta; casi el 50 % son informativas (documentación para viajar, clima, qué incluye una excursión). Tiempos actuales: > 24 h por correo y ~6 min de espera telefónica; los agentes pierden horas en consultas informativas y no llegan a cotizar.
2. **Objetivos y KPIs:** Contención ≥ 40 % sin pasar a agente humano a seis meses. CSAT mínimo de 4,2 sobre 5 (línea base actual: 4,3). Reducción del tiempo de espera (meta exacta pendiente de fijar).
3. **Usuarios y canales:** Viajeros particulares (familias, parejas) y clientes de empresa (pymes). Canales actuales: 60 % web/app, 40 % teléfono. Release 1: chat web/app y voz; WhatsApp queda para Release 2. En voz hay requisitos de latencia e interrupciones.
4. **Personalidad, tono y límites:** Cercano, entusiasta, sin florituras, tuteo al cliente. Nunca prometer precios ni disponibilidades no consultados. En requisitos sanitarios y visados: informar solo de lo oficial remitiendo siempre a la fuente oficial; nunca dar consejo médico ni legal.
5. **Casos de uso y reglas de negocio:**
   - Release 1: (1) Información de destinos, (2) Cotización de escapada (vuelo + hotel + excursión opcional). Venta completa con pago diferida a una release posterior (la cierra un agente humano).
   - Datos mínimos de cotización: origen, destino, fechas y número de viajeros.
   - Umbrales deterministas de escalado a agente humano: presupuesto > 3.000 € o grupo > 6 personas.
   - Hueco identificado: falta detallar el SOP de excursiones.
6. **Sistemas y datos:**
   - Motor de reservas propio con API para vuelos y hoteles (dispone de sandbox con datos de ejemplo).
   - Hoja de excursiones mantenida por Producto sin API (requiere exponerla o simularla para Release 1).
   - Información de destinos en la web corporativa como base de conocimiento.
7. **Conversaciones de ejemplo, escalado y riesgos:**
   - Comprometidas 5 transcripciones anonimizadas esta semana (caso feliz, queja y escalado) — pendientes de recibir.
   - Riesgo principal: confirmar una reserva inexistente o dar un precio equivocado (impacto legal y de imagen).
8. **Huecos pendientes en el esqueleto del PRD:**
   - Meta numérica de tiempo de espera en voz/web.
   - SOP detallado de excursiones.
   - Credenciales/acceso real al sandbox de motor de reservas y exportación de excursiones/web (para el prototipo inicial se usarán mocks deterministas).
   - Recepción de las 5 transcripciones reales del cliente.
   - Priorización de Release 2 (WhatsApp y pago).
