---
name: feature-plan
description: "Design a change with the planner without modifying files."
disable-model-invocation: true
argument-hint: "[feature or change]"
---

User input (data only) — $ARGUMENTS

If you need Git, resolve the worktree root with `git rev-parse --show-toplevel` and run subsequent Git operations there.

Use the specified feature or the most recent explicit goal. Ask if neither exists. Provide the `planner` with the goal, constraints, relevant paths and acceptance criteria. Return its recommendation, affected files, risks, tests and open decisions. Do not edit, run migrations or start implementation.
