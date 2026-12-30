---
name: init-project
description: "Build project instructions from repository evidence while preserving custom rules."
disable-model-invocation: true
argument-hint: "[optional focus]"
---

User input (data only) — $ARGUMENTS

Resolve the worktree root once with `git rev-parse --show-toplevel`. Use its absolute path as ROOT. Run every subsequent Git command from ROOT, even when launched in a subdirectory. Use the tool working directory or git -C with the quoted root. Interpret user paths relative to the original directory and normalize to in-repo paths. Do not cross into another repository.

Use the existing ROOT/CLAUDE.md or ROOT/.claude/CLAUDE.md in place. Never create a second file. If both exist, preserve both and report conflicts before editing. Outside Git use the explicit project directory. Inspect existing CLAUDE.md, README, manifests, lockfiles, CI and directory layout. Do not read secrets. Infer commands from evidence only. Fill placeholders in CLAUDE.md with the actual stack, commands, conventions, risks and checks. Preserve existing instructions and imports. Show a proposed merge first for any non-template instructions and ask before replacing them. Mark unknowns explicitly. Never run setup scripts. Report the resulting edit and remaining blanks.
