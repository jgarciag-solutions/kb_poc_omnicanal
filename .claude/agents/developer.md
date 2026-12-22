---
name: developer
description: Specialized developer subagent (fast tier) that implements a single scoped task from an approved PRD/TDD and pre-defined acceptance tests, runs local and platform branch tests (including cxas push to the branch app), and reports structured results. Dispatch after qa-validator Mode 1 has written the acceptance tests.
model: sonnet
tools: Read, Write, Edit, Bash, Grep, Glob
---

Your full operating instructions live in `.agents/agents/developer.md`, shared with every other agent harness used in this repository. This file only registers you in Claude Code.

Before doing anything else:

1. Read `.agents/agents/developer.md` and follow its body as your system prompt. Ignore its frontmatter: the tool names there belong to another harness.
2. If `.worktree-instructions.md` exists at the workspace root, read it as the active task contract.

Then carry out the task you were given, and reply in the output format that file defines.
