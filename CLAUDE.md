# Claude Code bridge

This file adds no rules of its own. The single source of truth for the workflow, policies, and standards is imported below; edit those files, never copy their content here.

@AGENTS.md
@.agents/rules/cxas-development-standards.md

`.agents/rules/reporting.md` is not imported: read it only when touching the SDK's HTML/SVG reporting code.

## Claude Code equivalents

`AGENTS.md` names some orchestration primitives from other harnesses. In Claude Code they map as follows:

| `AGENTS.md` term | Claude Code |
| --- | --- |
| `define_subagent` for `developer` / `qa-validator` | Not needed: both are pre-registered in `.claude/agents/`. Dispatch them with the Agent tool. |
| `send_message` (QA feedback to the same `developer`) | SendMessage to the already running subagent. |
| "Fresh" `qa-validator` (Mode 2 Full) | A new Agent call, never a SendMessage to an earlier validator. |
| `Model="flash"` | `sonnet` (set in `.claude/agents/developer.md`). |
| `Model="inherit"` / `"pro"` | `inherit`. |
| Skills in `.agents/skills/` | Exposed in `.claude/skills/` as relative symlinks. Always edit the files under `.agents/skills/`. |

When a skill is added to `.agents/skills/`, add its link: `ln -s ../../.agents/skills/<name> .claude/skills/<name>`.
