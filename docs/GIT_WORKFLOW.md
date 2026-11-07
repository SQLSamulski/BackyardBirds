# Git / Codex workflow for a returning developer

**You only need four ideas:**
- `main`: approved, working baseline.
- **Branch**: a safe workspace for one new change.
- **Commit**: a saved snapshot with a meaningful message.
- **Pull request (PR)**: request to review a branch before merging into `main`.

## Routine for every Codex task

1. Pull/sync `main` and start a named `feat/...` branch.
2. Give Codex one bounded task and tell it to read `AGENTS.md`.
3. Codex edits/tests on its branch and opens a PR with a preview if visual.
4. Review PR's `Files changed`, screenshots and green checks. Ask for corrections on the same PR.
5. **Squash and merge** when the change is acceptable. Then sync `main` in VS Code/GitHub Desktop.

No force pushes, tricky rebases, or multiple open Codex tasks needed.

## Initial commit

This repository foundation is a one-time initial configuration commit to `main`. Subsequent implementation follows branches and PRs.

## Secrets

Never add `.env` or appdata files. Use `.env.example` as the only tracked config template. If a key is accidentally committed, revoke/rotate it immediately; deleting from current files does not erase Git history.

## Emergency rollback

For a bad merged change, use GitHub's `Revert` PR workflow or redeploy the previously tagged image; don't rewrite shared history.
