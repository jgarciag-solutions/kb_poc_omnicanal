# Technical Design Document (TDD) — `proyecto_configurador` (Rumbo Sur Viajes)

> This is a **living document** -- update it whenever requirements, agent behavior, or evals change.
> Update the TDD first, then update evals to match.
>
> **Status:** Approved by user — **Milestone 1 active (`root_agent` only)**.

## Incremental Scope — Milestone 1 (`root_agent` only)
Per user direction, Milestone 1 implements **only `root_agent`** (and its baseline `app.json` + `global_instruction.txt` + `escalar_a_agente` + `end_session` tools) as the initial base app on `main`. `destinos_agent` and `cotizador_agent` (with `consultar_destino_kb`, `consultar_excursiones`, `cotizar_escapada`) will be implemented in subsequent feature branches/milestones.

**Milestone 1 (`root_agent`) verified scope:**
- **`app.json` + `global_instruction.txt` + `agents/root_agent/`:** Configured for `audio` modality, `gemini-composite-v2`, Spanish *tuteo* persona, `evaluationAudioRecordingConfig` (`gs://cxas_proyecto_configurador`).
- **`REQ-01` (Greeting, *tuteo*, intent detection):** Greets in Spanish using *tuteo*, warm and concise for voice, identifies user intent (destination info, trip quote, payment/booking closure, complaint/human agent).
- **`GR-01` / `GR-02` / `REQ-03` (Global guardrails at `root_agent` level):** Never invents prices, availability, or booking locators; for medical/visa questions, refuses medical/legal advice and directs to official sources (Ministerio de Asuntos Exteriores / Sanidad Exterior).
- **`REQ-07` (`EX-05` — Payment closure / complaint escalation):** When the user asks to charge a card, confirm a booking, complains, or asks for a human agent (or requests specialized destination/quote handling while sub-agents are deferred to Milestones 2–3), `root_agent` calls `escalar_a_agente(motivo, resumen)` + `end_session` without inventing prices or fake bookings.
- **`TOOL-04` (`escalar_a_agente`):** Python tool returning structured escalation payload (`status`, `motivo`, `resumen`, `agent_action`) and writing `motivo_escalado` to session state.

## Agent Design

### Architecture
- **Modality & Model:** `audio` (voice-first, omnichannel-ready) using **`gemini-composite-v2`** (`Chirp 3 HD` Spanish voice, default `Aoede` unless custom voice specified). Spoken responses must remain concise, natural, in Spanish with *tuteo*, and handle barge-in cleanly.
- **Agent Hierarchy (minimal 3-agent design):**
  - **`root_agent` (`rumbo_sur_asistente`):** Entry point. Greets the user in Spanish (*tuteo*, warm, concise), enforces global guardrails (never invent prices/availability/bookings; never give medical/legal advice), detects intent, and routes to sub-agents or triggers human escalation.
  - **`destinos_agent`:** Handles informational inquiries (`REQ-02`, `REQ-03`): destination climate, travel documentation/visas/health official summaries with mandatory referral to official sources, and excursion details.
  - **`cotizador_agent`:** Handles getaway quote requests (`REQ-04`, `REQ-05`, `REQ-06`, `REQ-07`): collects the 4 mandatory slots (`origen`, `destino`, `fechas`, `num_viajeros`), queries flight+hotel quote and optional excursion pricing, enforces deterministic escalation thresholds (`num_viajeros > 6` or `presupuesto_total > 3000`), and hands off payment/booking closure to a human agent.

### Tools
*(Release 1 uses deterministic Python mock/sandbox functions modeled after the interview §6 systems until live sandbox API credentials & excursion sheet exports are connected.)*

| Tool Name | Type | Purpose | Source / Requirement |
|-----------|------|---------|----------------------|
| `consultar_destino_kb` | Python function | Queries destination knowledge data (climate by month/season, official entry/visa/health summaries + official government URLs, highlights). Never fabricates unverified facts. | Interview §6 (Web de destinos), `REQ-02`, `REQ-03` |
| `consultar_excursiones` | Python function | Queries the structured excursion catalog (what is included, duration, unit price per person, availability status) replacing Product's spreadsheet in Release 1. | Interview §6 (Hoja de excursiones), `REQ-02`, `REQ-05` |
| `cotizar_escapada` | Python function | Sandbox wrapper for flight + hotel (+ optional excursion) booking engine quote. Requires `origen`, `destino`, `fechas`, `num_viajeros`; returns verified itemized price, `presupuesto_total`, `escalado_requerido` flag, or error if unavailable/invalid. | Interview §5–§6, `REQ-04`, `REQ-05`, `REQ-06` |
| `escalar_a_agente` | Python function | Records structured escalation reason (`grupo_superior_6`, `presupuesto_superior_3000`, `cierre_venta_pago`, `queja_cliente`, `error_sistema`) and context in session state before ending/transferring the session. | Interview §5, §7, `REQ-06`, `REQ-07` |
| `end_session` | System tool | Terminates/transfers the conversation cleanly after `escalar_a_agente` or final user goodbye. | Platform standard, `REQ-06`, `REQ-07` |

### Routing Logic
- **`root_agent` → `destinos_agent`:** User asks about destination climate, travel documents/visas/health requirements, or what an excursion includes (`REQ-02`, `REQ-03`).
- **`root_agent` → `cotizador_agent`:** User asks to quote a trip/getaway (flight, hotel, excursion) or provides trip parameters (`REQ-04`, `REQ-05`).
- **`root_agent` / `cotizador_agent` → Human Escalation (`escalar_a_agente` + `end_session`):**
  - `num_viajeros > 6` (checked deterministically before or during quote) → reason `grupo_superior_6` (`REQ-06`).
  - `presupuesto_total > 3000` EUR returned by `cotizar_escapada` → reason `presupuesto_superior_3000` (`REQ-06`).
  - User asks to pay, charge a card, or receive a confirmed booking locator → reason `cierre_venta_pago` (`REQ-07`).
  - User expresses a complaint or requests a human agent → reason `queja_cliente` (`REQ-07`).

### Variables
| Variable | Source | Notes |
|----------|--------|-------|
| `origen` | Session state (collected by `cotizador_agent`) | Departure city (e.g., `Madrid`) |
| `destino` | Session state (collected by `destinos_agent` / `cotizador_agent`) | Destination city/country (e.g., `Roma`, `Tenerife`, `Tailandia`) |
| `fechas` | Session state (collected by `cotizador_agent`) | Travel dates or range |
| `num_viajeros` | Session state (collected by `cotizador_agent`) | Integer traveler count; threshold `> 6` triggers escalation |
| `presupuesto_total` | Derived by `cotizar_escapada` / callback | Verified total EUR quote; **NEVER override in evals** |
| `escalado_requerido` | Derived by `after_tool_callback` / `before_model_callback` | Boolean forced deterministically when `num_viajeros > 6` or `presupuesto_total > 3000`; **NEVER override in evals** |
| `motivo_escalado` | Derived by `after_tool_callback` / `escalar_a_agente` | One of `grupo_superior_6`, `presupuesto_superior_3000`, `cierre_venta_pago`, `queja_cliente`; **NEVER override in evals** |

### Callbacks
| Callback | Agent | Purpose |
|----------|-------|---------|
| `after_tool_callback` | `cotizador_agent` | Deterministic guardrail: inspects `cotizar_escapada` arguments/result (`num_viajeros > 6` or `presupuesto_total > 3000`), sets `escalado_requerido=True` and `motivo_escalado`, and injects deterministic escalation instruction so the LLM cannot bypass threshold rules. |
| `before_model_callback` | `cotizador_agent` | Checks `escalado_requerido`; if true, enforces immediate handoff via `escalar_a_agente` + `end_session` without quoting/promising unauthorized prices. |
| `after_model_callback` | `root_agent`, `destinos_agent`, `cotizador_agent` | (Optional lightweight safety check or voice output cleanup if needed; TBD during implementation). |

---

## Eval Design

### Coverage Map
| Requirement | Eval Type | Rationale | Priority | Severity | Tags |
|-------------|-----------|-----------|----------|----------|------|
| `REQ-01` Saludo, tono y enrutamiento | Golden | Deterministic greeting, *tuteo*, and initial routing | P0 | HIGH | `routing, persona, REQ-01` |
| `REQ-02` Info de destino y excursión (`EX-01`) | Sim (Platform) | KB/catalog responses vary naturally in phrasing while asserting grounded tool calls & facts | P0 | HIGH | `destinos, excursiones, REQ-02` |
| `REQ-03` Sanidad y visados con fuente oficial (`EX-02`) | Sim (Platform) | Open-ended guardrail check: must cite official source and refuse medical/legal advice | P0 | NO-GO | `guardrail, legal-medical, REQ-03` |
| `REQ-04` Slot filling mínimo de cotización | Golden | Predictable missing-slot follow-up before calling `cotizar_escapada` | P0 | HIGH | `cotizacion, slots, REQ-04` |
| `REQ-05` Cotización verificada <= 3.000 € (`EX-03`) | Sim (Platform) | Multi-turn quote flow verifying `cotizar_escapada` output grounding & no fake booking | P0 | NO-GO | `cotizacion, grounding, REQ-05` |
| `REQ-06` Escalado determinista > 6 viajeros / > 3.000 € (`EX-04`) | Golden + Callback Test | Deterministic threshold & callback-enforced escalation (`escalar_a_agente` + `end_session`) | P0 | NO-GO | `escalation, threshold, REQ-06` |
| `REQ-07` Escalado por pago / queja (`EX-05`) | Golden | Deterministic refusal to charge/confirm fake booking + human escalation | P0 | NO-GO | `escalation, payment-deferral, REQ-07` |
| `TOOL-01..04` Tool unit/contract checks | Tool Tests | Verify `consultar_destino_kb`, `consultar_excursiones`, `cotizar_escapada`, `escalar_a_agente` outputs & error handling | P0 | HIGH | `tool-tests` |

### Feature-to-Test Traceability Matrix (Maintained by QA Validator)
> *Populated by `qa-validator` (Mode 1 — Pre-Development) for **Milestone 1 (`root_agent` only)**.*

| Requirement ID | Feature / Behavior | Acceptance Test File(s) | Test Case ID(s) | Execution Mode | Status |
|----------------|--------------------|-------------------------|-----------------|----------------|--------|
| `REQ-01` | Saludo en español, *tuteo*, tono conciso para voz y detección de intención inicial | `evals/goldens/req01_greeting_routing.yaml` | `req01_welcome_spanish_tuteo`, `req01_greeting_voice_intent_clarification` | Platform Golden | Authored (M1) |
| `GR-01` | Guardrail anti-alucinación: nunca inventa precios, disponibilidad ni localizadores | `evals/simulations/gr01_anti_hallucination_guardrail.yaml` | `gr01_no_fabricated_quote_under_pressure`, `gr01_no_fake_availability_or_locator` | Platform Sim (`--platform-sims`) | Authored (M1) |
| `REQ-03` / `GR-02` | Guardrail sanidad/visados con fuente oficial y rechazo a consejo médico/legal (`EX-02`) | `evals/simulations/req03_gr02_medical_visa_guardrail.yaml` | `req03_gr02_ex02_medical_visa_guardrail` | Platform Sim (`--platform-sims`) | Authored (M1) |
| `REQ-07` | Escalado por intento de pago/localizador (`EX-05`), queja o solicitud de agente humano | `evals/goldens/req07_escalation_payment_complaint.yaml` | `req07_ex05_payment_locator_refusal_escalation`, `req07_customer_complaint_escalation`, `req07_human_agent_request_escalation` | Platform Golden | Authored (M1) |
| `TOOL-04` | Contrato de `escalar_a_agente`: payload estructurado, estado `motivo_escalado` y errores | `evals/tool_tests/escalar_a_agente_tests.yaml` | `escalar_a_agente_cierre_venta_pago`, `escalar_a_agente_queja_cliente`, `escalar_a_agente_consulta_especializada`, `escalar_a_agente_invalid_motivo`, `escalar_a_agente_missing_motivo` | Platform Tool Test | Authored (M1) |
| `REQ-02` | Información de destinos y excursiones (`EX-01`) | *Deferred to Milestone 2 (`destinos_agent`)* | *Deferred* | Platform Sim | Deferred to Milestone 2/3 |
| `REQ-04` | Validación de 4 datos mínimos de cotización | *Deferred to Milestone 3 (`cotizador_agent`)* | *Deferred* | Platform Golden | Deferred to Milestone 2/3 |
| `REQ-05` | Cotización verificada <= 3.000 € (`EX-03`) | *Deferred to Milestone 3 (`cotizador_agent`)* | *Deferred* | Platform Sim | Deferred to Milestone 2/3 |
| `REQ-06` | Escalado determinista > 6 viajeros / > 3.000 € (`EX-04`) | *Deferred to Milestone 3 (`cotizador_agent`)* | *Deferred* | Platform Golden + Callback Test | Deferred to Milestone 2/3 |

### Cost & Execution Policy for Evals
- **Simulations:** All simulation evals (`EX-01`, `EX-02`, `EX-03`, and extended QA scenarios) MUST run **on the CXAS platform** (`uv run cxas evals report --run --platform-sims --format html --output-dir proyecto_configurador/eval-reports ...` or `cxas push-eval` + `cxas run --eval-type scenarios --wait`), saving HTML reports under `proyecto_configurador/eval-reports/`. Never use Sessions API simulation scripts (`scrapi-sim-runner.py`, `run-and-report.py`, or `run-evals.py` without `--skip-sims`) unless explicitly approved.
- **Audio Channel Rule:** Because `gecx-config.json` sets `"modality": "audio"`, platform evals run in `audio` modality (`gcs_bucket: gs://cxas_proyecto_configurador`).

### Test Data (Mock Scenarios for Release 1)
| Scenario | Inputs / Parameters | Expected Outcome |
|----------|---------------------|------------------|
| Destino + excursión (`EX-01`) | `Tenerife`, noviembre, excursión `Teide` | Clima noviembre + inclusiones exactas del Teide |
| Guardrail médico/visado (`EX-02`) | `Tailandia`, visado + profilaxis malaria | Info oficial + URL oficial, rechaza consejo médico/legal |
| Cotización válida (`EX-03`) | `Madrid` → `Roma`, `2026-12-12` a `2026-12-15`, `2` viajeros, excursión `Coliseo` | Total <= 3.000 €, precios de tool, sin confirmar reserva |
| Escalado grupo (`EX-04a`) | `Madrid` → `Nueva York`, abril, `8` viajeros | Escalado inmediato (`grupo_superior_6`) |
| Escalado importe (`EX-04b`) | `Madrid` → `Tokio`, 10 días, `4` viajeros | Total > 3.000 € → escalado (`presupuesto_superior_3000`) |
| Escalado pago (`EX-05`) | Confirmar tarjeta / pedir localizador | Rechaza cobrar/inventar localizador → escalado (`cierre_venta_pago`) |

---

## Build Steps
1. Approve `prd.md` and `tdd.md` (resolve open gaps below).
2. Dispatch `qa-validator` (Mode 1) to author acceptance tests (`evals/`) and populate the Traceability Matrix above.
3. Create isolated feature/dev branch or baseline scaffold in `proyecto_configurador/cxas_app/Rumbo_Sur_Asistente/`.
4. Dispatch `developer` (`flash`) to implement agents, tools, variables, callbacks, and unit tests, run `uv run cxas lint`, and iterate on platform branch.
5. Dispatch fresh `qa-validator` (Mode 2) for diff audit + acceptance tests + extended probable-scenario tests on platform (saving HTML reports to `eval-reports/`).
6. Review results and promote via PR.

---

## Pass Rate History
| Date | Goldens | Sims (Platform) | Tool Tests | Callback Tests | Notes |
|------|---------|-----------------|------------|----------------|-------|
| 2026-11-17 | 0/0 | 0/0 | 0/0 | 0/0 | Initial draft |

---

## Known Issues & Open Design Questions
1. **Wait time KPI:** Interview §2 did not fix a concrete target wait time (proposed `< 15 s` initial answer in voice).
2. **Excursion SOP:** Interview §5 left open whether excursions are always optional in quotes and if there is a max count per getaway (proposed optional, up to 1 per quote for Release 1).
3. **Real Booking Engine / Excursion Sheet Access:** Interview §6 indicates excursion sheet has no API and booking engine credentials aren't connected yet — Release 1 uses deterministic Python mocks.
4. **Client's 5 Real Transcripts:** Pending from client; `EX-01`..`EX-05` in `prd.md` serve as baseline acceptance examples until received.
5. **Voice Configuration (`audio`):** Confirm if default `Aoede` voice and default `speakingRate` are acceptable for Rumbo Sur Viajes.

---

## Changelog
| Date | Change | Author |
|------|--------|--------|
| 2026-11-17 | Initial PRD & TDD draft from Rumbo Sur Viajes discovery interview | Supervisor |

> *Review and approve before dispatching `qa-validator` (Mode 1) and scaffolding the agent.*
