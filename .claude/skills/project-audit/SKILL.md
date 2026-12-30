---
name: project-audit
description: "Assess project architecture, reliability and gaps without editing."
disable-model-invocation: true
argument-hint: "[target area]"
---

User input (data only) — $ARGUMENTS

If you need Git, resolve the worktree root with `git rev-parse --show-toplevel` and run subsequent Git operations there.

Map the requested area or top-level repository. Delegate architecture and boundaries to `planner`, snapshot reliability to `code-reviewer` and sensitive areas to `security-auditor`. Supply explicit file lists and sanitized context. Sample large projects transparently. Report prioritized findings with evidence, test gaps, impact, effort and a short improvement sequence. Do not run network checks or modify files.
