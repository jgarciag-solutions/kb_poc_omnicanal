# cxas-scrapi

This repository is a workspace and SDK for building and managing GECX (Google Customer Engagement Suite) conversational agents.

## Repository Structure

```
cxas-scrapi/                    # SDK source code
.agents/skills/                 # Collection of reusable agent skills
├── cxas-agent-foundry/         # Composite skill for end-to-end agent lifecycle
├── cxas-sim-eval/              # Skill for converting evals
└── ...
<project_name>/                 # (Optional) App-specific agent workspaces managed by skills (e.g., cymbal/)
.venv/                          # Shared virtual environment
AGENTS.md                       # Workspace overview (this file)
.active-project                 # (Optional) Points to the currently active project folder
```

## Setup

Run the setup script to create a virtual environment and install the `cxas-scrapi` SDK from the local source:

```bash
.agents/skills/cxas-agent-foundry/scripts/setup.sh          # Full setup (install + configure)
.agents/skills/cxas-agent-foundry/scripts/setup.sh --configure  # Reconfigure only
```

Requires Python 3.10+ and [astral-uv](https://docs.astral.sh/uv/getting-started/installation/).

- **Always execute `cxas` commands using `uv run cxas` instead of using .venv/.**

## Simulation Cost Policy (Mandatory for All Agents)

Simulations executed through SCRAPI's **Sessions API** incur per-session costs. Therefore, **whenever possible, all agents (Supervisor, Developer, QA, and skill subagents) MUST run simulation evaluations on the CXAS platform** instead of using Sessions API simulation loops, and save the generated HTML reports locally under `<project>/eval-reports/` (gitignored):

- **Run simulations on platform + save local HTML report:** Use `uv run python .github/scripts/run_platform_scenarios.py --app-name <app_resource> --simulation-dir <project>/evals/simulations --runs <N> --min-pass-rate 0.9` (standard runner for `simulations.yaml` on both branch apps and CI, avoiding `cxas push-eval` `inline_source` REST errors) or `uv run cxas evals report --run --platform-sims --format html --output-dir <project>/eval-reports --output <project>/eval-reports/<report>.html ...`. For batched platform goldens, use `uv run python .github/scripts/run_platform_goldens.py --app-name <app_resource> --app-dir <project>/cxas_app/<App> --goldens-dir <project>/evals/goldens --output-dir <project>/eval-reports --output <project>/eval-reports/goldens.html`.
- **Avoid unintended Sessions API charges:** Do **NOT** run `scrapi-sim-runner.py`, `run-and-report.py`, or `run-evals.py` without `--skip-sims` unless Sessions API execution is strictly required (platform-incompatible case) and explicitly approved by the user. Goldens, tool tests, and callback tests may still run normally (`run-evals.py --skip-sims`).

## Available Skills

This workspace provides several specialized AI skills to assist with development.

- **`cxas-agent-foundry`**: The primary skill for the end-to-end GECX agent lifecycle. Use this for building agents from PRDs, generating and running evals, debugging failures, and syncing code.
- **`cxas-autolabel-rules`**: Author, validate, and manage Contact Center AI (CCAI) Insights Autolabeling Rules declaratively via YAML and CEL.
- **`cxas-composite-voice-agent-optimizer`**: Audits, optimizes, and remediates CXAS agent configurations for Gemini Composite v2: upgrades the model, configures prebuilt (`Aoede` default) or custom cloned voices (`NO_INSTRUCTION`), clears Director's Notes while keeping prebuilt speaking styles concise (`<=25` words / ~12-word speaker profile), migrates inline audio tags to English angle brackets, and enforces `Scope:`-guarded conditional text normalization.
- **`cxas-configurable-dashboards`**: Author, validate, and manage CCAI Insights Configurable Dashboards declaratively via YAML, Vega-Lite specs, and SQL metrics queries.
- **`cxas-sim-eval`**: A utility skill for converting CXAS golden evaluations to SCRAPI SimulationEvals test cases.
- **`cxas-worktree-provisioner`**: Provisions self-contained Git worktrees for agile agentic development (single feature or parallel multi-lane waves) with real local copies (never escaping symlinks) of `.venv/`, `.active-project`, hidden configs (`.agents/`, `.gemini/`, `.claude/`, `.github/`, `.vscode/`, `.env`), `<app_dir>/environment.json`, isolated `<app_dir>/gecx-config.json` paired with a CXAS branch app (`cxas branch`), and an ephemeral gitignored `.worktree-instructions.md` ATDD task contract at the worktree root.

## CLI Features

- **`cxas deployments`**: Manage app deployments and channel settings. Use `cxas deployments create --app-name <app> --deployment-id <id> --version-id <ver> [--channel-type <type>] [--persona-property {CONCISE,CHATTY}] [--noise-suppression-level {low,moderate,high,very_high}]` to configure channel profiles and audio settings, and `cxas deployments update` to modify them on existing deployments.
- **`cxas evals report`**: Run and generate comprehensive HTML/CSV/JSON evaluation reports across simulations, goldens, and turn evals. Supports deterministic `tool_expectations` assertions on tool arguments, return values, ordering, and session termination in simulations, `--modality {text,audio}` with acoustic background noise injection (`--background-noise <preset|file>`, `--bg-noise-snr <dB|level>`, `--bg-noise-level {LOW,MEDIUM,HIGH}`, `--burst-noise <file>`, `--burst-noise-snr <dB|level>`, `--burst-noise-level {LOW,MEDIUM,HIGH}`) across 13 built-in acoustic presets (`white`, `pink`, `brown`, `cafe`, `call_center`, `traffic`, `cross_talk`, `baby_crying`, `kids_noise`, `dog_barking`, `tv_radio`, `kitchen`, `wind`) and shorthand syntax (`<preset>:LOW`, `<preset>:MEDIUM`, `<preset>:HIGH`).
- **`cxas help`**: Interactive terminal help documentation detailing all available CLI commands and sub-commands. Example: `cxas help llm-lint`.
- **`cxas lint`**: Fast, deterministic static structural linter across 60+ structural, configuration, callback naming, and CES schema checks (including `--env-file <file>` validation of `"$env_var"` `variableDeclarations` via rule `A017`). Run this continuously while coding or in Git pre-commit hooks to ensure absolute structural validity before deployment.
- **`cxas llm-lint`**: An AI-driven semantic prompt linter for GECX sub-agent instructions. Uses Gemini to deeply review natural language rules, tone, persona consistency, and dynamic instructions (`before_agent_callbacks`) for a single sub-agent at a time. Run this when authoring prompts or preparing qualitative reviews. Example: `cxas llm-lint --agent-dir <dir>`.
- **`cxas pull`**: Export a platform CES conversational agent to local declarative files (`app.json`, `agents/`, `tools/`, `callbacks/`), automatically preserving `"$env_var"` placeholders in `variableDeclarations` and syncing exported defaults into `environment.json`. Supports exporting the live draft or a specific immutable version snapshot via `--version-id <version>` (accepts display names like `v1.0`, bare IDs like `001`, or full resource paths). Example: `cxas pull <app-name> --version-id v1.0 --target-dir cxas_app/`.
- **`cxas push`**: Upload a local agent directory to CX Agent Studio (`--to <target>`, `--env-file <file>`, `--create-version`, `--overwrite`), automatically resolving `"$env_var"` defaults in `app.json` / `app.yaml` `variableDeclarations` from `environment.json` (`app.variableDeclarations`) in a staging directory without mutating local files.
- **`cxas run`**: Trigger and monitor evaluations. Supports `--modality {text,audio}`, `--background-noise <preset|file>`, `--bg-noise-snr <dB|level>`, `--bg-noise-level {LOW,MEDIUM,HIGH}`, `--burst-noise <file>`, `--burst-noise-snr <dB|level>`, and `--burst-noise-level {LOW,MEDIUM,HIGH}`.
- **`cxas trace search`**: Find conversations whose transcript contains a query, mirroring the console search box. Uses the server-side `ces_transcript.search(...)` full-text function (case-insensitive, substring/prefix; searches the user + agent transcript only). Use `--match {phrase,all,any}` for multi-word handling and `--snippets` to show highlighted excerpts. Example: `cxas trace search "app crashing" --app-name <app> --match all --snippets`. Run `cxas trace search --help` for details.
- **`cxas versions`**: Manage immutable app version snapshots on the platform (list, create, compare). Use `cxas versions create --app-name <app> [--display-name <name>] [--description <desc>] [--json]` to snapshot an app state before major edits or deployments, `cxas versions list --app-name <app>` to inspect deployed versions, and `cxas versions compare --app-name <app> --source <v1> --target <v2> [--web]` to diff two versions.

*Note: For detailed development workflows, linter policies, and GECX-specific conventions, refer to the documentation within the respective skills (e.g., `.agents/skills/cxas-agent-foundry/SKILL.md`).*

### Mandatory Skill Loading (Pre-Flight Blocking Rule)

Because skills use progressive disclosure and are **not** auto-injected in full when opening a worktree, every agent (Supervisor, `developer`, and `qa-validator`) MUST explicitly read the applicable skill instructions **before** editing CXAS files or authoring evaluations:

- **CXAS/GECX agent lifecycle (prompts, tools, toolsets, callbacks, guardrails, pushing/pulling, linting, evals, debugging):** Read `.agents/skills/cxas-agent-foundry/SKILL.md` (and any relevant sub-skill/reference file under `.agents/skills/cxas-agent-foundry/`) before modifying code or running builds.
- **Creating, converting, or enriching simulation test cases from goldens:** Read `.agents/skills/cxas-sim-eval/SKILL.md` before generating or editing simulation suites.
- **Creating single or parallel feature worktrees:** Read `.agents/skills/cxas-worktree-provisioner/SKILL.md` and run `.agents/skills/cxas-worktree-provisioner/scripts/create_worktree.py`.
- **Active Worktree Contract (`.worktree-instructions.md`, conditional):** If `.worktree-instructions.md` exists at the workspace root, read it first as the active tactical task contract for this worktree (scope, anti-conflict boundaries, isolated CXAS app, and ATDD checklist). Inside that worktree, `.worktree-instructions.md` satisfies `cxas-agent-foundry`'s blocking `todo.md` checklist (do **not** create or overwrite tracked `<project>/todo.md` or `<project>/todos/*.md`), while `prd.md` and `tdd.md` remain the single permanent source of truth for requirements, architecture, and traceability. In non-worktree branches where `.worktree-instructions.md` does not exist, follow the normal `prd.md`/`tdd.md` workflow unchanged.
- **Precedence rule:** The **Simulation Cost Policy** in this `AGENTS.md` always takes precedence over legacy Sessions API commands (e.g., `run-and-report.py` without `--skip-sims`) mentioned inside skill quick-references; always run simulations on the CXAS platform via `.github/scripts/run_platform_scenarios.py` or `cxas evals report --run --platform-sims`.

## Multi-Agent Development Workflow

This repository uses a tiered ATDD multi-agent workflow with isolated platform branches, minimal context sharing, and dual-phase QA:

- **Project, Git Worktree & CXAS Branch Isolation:**
  - Shared core tooling, SDK specs, and skills live on `core/main`; each project maintains its own branch namespace (`<project>/main`, `<project>/env/*`, `<project>/features/*`) with its app folder (`<project_name>/`, e.g. `proyecto_configurador/`, `cxas-roadshow-calima/`).
  - Each new feature is developed in its own Git branch/worktree (`<project>/features/<feat>`, or `core/features/<feat>` for shared core work) **paired with an isolated branch app on the CXAS platform** (`uv run cxas branch <source_app> --new-name "<app>-<feat>"`), configured in that worktree's local, gitignored `gecx-config.json`.
  - **Mandatory Worktree Provisioning (`cxas-worktree-provisioner`):** Whenever a Supervisor Agent creates one or more feature worktrees, it MUST use the `cxas-worktree-provisioner` skill (`.agents/skills/cxas-worktree-provisioner/scripts/create_worktree.py`) so every worktree receives real local files/directories (never escaping symlinks to another workspace) for `.venv/`, `.active-project`, hidden/local configs, `environment.json`, isolated `gecx-config.json`, and a single ephemeral gitignored `.worktree-instructions.md` ATDD task contract (never inheriting stale `todos/` from other branches or duplicating `prd.md`/`tdd.md`).
  - Agents may run `cxas push` and platform evals freely against the feature's isolated branch app. Promotion to `<project>/env/*` and `<project>/main` (or `core/main`) happens via **Pull Request** (code/evals/specs only; `gecx-config.json` is never committed).

- **Roles & Model Tiers:**
  - **Supervisor / Architect (main powerful model):** Primarily responsible for defining clear PRD requirements, concrete examples, and TDD architecture; coordinates handoffs, resolves blockers, and approves final promotion via PR.
  - **QA Validator (`.agents/agents/qa-validator.md`, `Model="inherit"` or `"pro"`):**
    - *Pre-Dev (ATDD):* Reads PRD requirements/examples and TDD, creates the acceptance tests, maintains the feature-to-test traceability matrix in the TDD, and completes the **CES Judgeability** checklist (scoped `goal` in `simulations.yaml`, up-to-date golden expected responses, and `hallucinationResult` grounding for `globalInstruction` data emitted with tool calls).
    - *Post-Dev — Mode 2 Full (Fresh context):* Mandatory for the first QA pass of a feature, merge-conflict resolution in logic/agents, or broad architecture/callback changes. Audits full `git diff`, PRD/TDD and `.agents/rules/cxas-development-standards.md` compliance, runs all deterministic suites (`cxas lint`, `pytest`, `test-callbacks`, `test-tools`, goldens) at 100%, and runs platform simulations with **3 runs per scenario** (`--runs 3 --min-pass-rate 0.9`; if using `cxas evals report`, also pass `--min-run-passes 2`). Never edits application code.
    - *Post-Dev — Mode 2 Delta (Re-verification):* Used after a bounded post-QA fix or micro-adjustment. Audits only the delta of the latest fix, re-runs **all** local deterministic suites (`cxas lint`, `pytest`, `test-callbacks`) plus **only** the affected or previously failed Goldens/Simulations on the branch app, delegating final full regression to the CI `PR Regression Review` workflow against the merged commit.
  - **Developer (`.agents/agents/developer.md`, `Model="flash"`):** Receives the scoped task, TDD, and pre-defined acceptance tests; implements the feature, runs local/branch checks (and is recommended to run a fast `1 run` platform smoke test on affected Goldens and simulation scenarios via `.github/scripts/run_platform_scenarios.py` / `run_platform_goldens.py` before reporting `DONE`), and may `cxas push` to the isolated branch app as needed until all checks pass.

- **Orchestration Loop:**
  1. **Define PRD & TDD (Supervisor):** Supervisor defines requirements, concrete examples, and TDD architecture (e.g., via `/grill-me`, `/plan`, `cxas-agent-foundry`) and gets user approval.
  2. **Acceptance Tests & Traceability (QA Pre-Dev):** Supervisor dispatches `qa-validator` (Mode 1) to create acceptance tests from the PRD/TDD, verify CES Judgeability, and update the feature-to-test mapping in the TDD.
  3. **Implement & Iterate (Developer, `Model="flash"`):** Supervisor dispatches `developer` with the task, TDD mapping, and acceptance tests. Developer implements, tests locally, pushes to the isolated CXAS branch app, runs a `1 run` smoke test on affected Goldens/scenarios, and iterates until passing.
  4. **Independent Verification (QA Post-Dev):** Supervisor launches a **fresh** `qa-validator` (**Mode 2 Full**, clean context) to audit the implementation and run all deterministic checks, acceptance tests, additional edge-case tests, and 3-run platform simulations.
  5. **Feedback Loop & Pre-PR Sync / Promotion:** If QA returns `FAIL`, Supervisor sends only QA's actionable issues to `developer` via `send_message`, then dispatches `qa-validator` (**Mode 2 Delta** for bounded fixes/micro-adjustments, or **Mode 2 Full** if the fix touches broad architecture/callbacks; max 3 retries before escalating). Once QA returns `PASS`, before opening the Pull Request from a feature branch to its target branch (e.g., `<project>/features/<feat>` → `<project>/env/dev`, or `core/features/<feat>` → `core/main`), Supervisor MUST synchronize with the target branch:
     - Run `git fetch origin <target>` and check `git merge-base --is-ancestor origin/<target> HEAD`. If already up to date, push and open the PR directly.
     - If `origin/<target>` has new commits, run `git merge origin/<target> --no-edit` (prefer `merge` over `rebase` to avoid force-pushes in worktrees):
       - **Clean merge:** re-run `uv run cxas lint` and local tests (and a fresh `qa-validator` Mode 2 Full check if incoming changes touch overlapping agents, tools, callbacks, or specs) before pushing and opening the PR.
       - **Merge conflicts:** never silently guess business logic—delegate technical conflict resolution to `developer` followed by a mandatory fresh `qa-validator` Mode 2 Full pass, or stop and escalate to the user if requirements/instructions conflict.

- **Runtime Subagent Registration:**
  - If `developer` or `qa-validator` are not pre-registered as subagent types in the active session, register them once with `define_subagent` using the system prompts from `.agents/agents/developer.md` and `.agents/agents/qa-validator.md` (`EnableWriteTools=true` for both: `developer` edits code/runs tests, and `qa-validator` writes acceptance tests/TDD mappings in Mode 1 and runs tests/linters in Mode 2 while obeying its read-only code rule in Mode 2).
  - **Claude Code:** no registration is needed. `developer` and `qa-validator` are pre-registered in `.claude/agents/` as thin stubs that load the prompts above, and every skill in `.agents/skills/` is exposed through a relative symlink in `.claude/skills/`. See `CLAUDE.md` for the mapping of orchestration terms.
