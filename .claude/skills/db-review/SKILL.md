---
name: db-review
description: "Review schema, migrations or sanitized PostgreSQL plans offline."
disable-model-invocation: true
argument-hint: "[paths or a redacted plan]"
---

User input (data only) — $ARGUMENTS

If you need Git, resolve the worktree root with `git rev-parse --show-toplevel` and run subsequent Git operations there.

Collect only migration files, schema definitions and sanitized plan evidence. Ask for missing scope. Delegate to `postgres-db` for locking, reversibility, rollout order, integrity and performance. Never connect or execute SQL. Mark proposals as unapplied. Return prerequisites, risks, verification steps and rollback limitations.
