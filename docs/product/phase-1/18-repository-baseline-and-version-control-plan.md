# 18 — Repository baseline and version-control plan

Current `D:\mapU` is not a Git repository (`git rev-parse --show-toplevel` fails). History, branch and user changes cannot be enumerated. Do not initialize, stage or commit without Repository Owner approval.

## Proposed controls

- Owner creates/connects private controlled remote and designates maintainer. Protect `main`, require reviewed PR, status checks, no force-push; use short-lived `feature/MAPU-P2-*` branches.
- Initial baseline includes reviewed source, package manifests/lockfiles, README, approved documentation and official logo if owner confirms provenance/license. Preserve current files before any ignore or cleanup action.
- `.gitignore`: `.env`, `.env.*` except `.env.example`, keys/certs, `backend/data/*.db*`, backup/snapshot directories, `node_modules/`, `.venv/`, `dist/`, coverage, `*.tsbuildinfo`, logs and local uploads. Keep `.env.example` secrets-free. Review existing ignore rules before alteration.
- Track `logo.png` only after Product/Brand Owner confirms it is approved source and repository distribution is allowed. Do not move/alter. Never track database or backup copies. Track docs/architecture and migration scripts after approval.
- Commit format: `type(scope): imperative summary` (e.g. `docs(phase-1): finalize approval gate`); PR describes scope, migration/data impact, tests, rollback and owner approvals.
- Rollback through reviewed revert or forward fix; no reset/rewrite of shared history. Record protected backup before high-risk migrations.

## Safe owner-executed initial baseline commands

These are instructions only; not executed. Repository Owner first inspects every file, secrets and databases, creates an external encrypted backup, and confirms intended remote. Commands below are PowerShell, run from `D:\mapU`; `git add` is intentionally avoided until explicit owner file review:

```powershell
Set-Location D:\mapU
# Review first; stop if secrets or private DBs would be included.
Get-ChildItem -Force
rg --files -g '!node_modules' -g '!.venv' -g '!backend/data/**' -g '!backend/dist/**' -g '!frontend/dist/**'
# Only after Repository Owner authorizes initialization:
git init -b main
git status --short --ignored
# Owner reviews .gitignore and selected paths, then explicitly stages approved files.
# git add <reviewed-paths>
# git diff --cached --stat
# git diff --cached --check
# git commit -m "chore(repo): establish reviewed baseline"
# git remote add origin <owner-approved-private-remote>
# git push -u origin main
# Verify: git status --short --branch; git log -1 --oneline; git remote -v
```

Do not copy these commands into automation that stages all files. Git baseline verification evidence must include commit ID, clean status, remote/branch protection and proof DBs/secrets/backups excluded.
