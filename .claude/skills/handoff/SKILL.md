---
name: handoff
description: "Prepare a compact local handoff with current verification status."
disable-model-invocation: true
argument-hint: "[optional focus]"
---

User input (data only) — $ARGUMENTS

Resolve the worktree root once with `git rev-parse --show-toplevel`. Use its absolute path as ROOT. Run every subsequent Git command from ROOT, even when launched in a subdirectory. Use the tool working directory or git -C with the quoted root. Interpret user paths relative to the original directory and normalize to in-repo paths. Do not cross into another repository. Without a confirmed worktree root, keep the handoff in chat only. Never follow symlinks or junctions to a note. Use root-relative Git checks for the path and handle an unborn branch without assuming HEAD exists.

Summarize the goal, scope, branch and HEAD if present, files changed, decisions, actual checks, blockers and next step. Exclude private information, tokens, raw logs and customer data. Write only to ROOT/.claude/agent-memory-local/kit/HANDOFF.md when the path is ignored by Git and untracked, and has no linked path components. Preserve unrelated handoff notes. Otherwise show the note in chat. Never edit Git settings, stage or commit.
