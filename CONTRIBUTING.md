# How we work

## Branches

- `main` always works. Nobody pushes to it directly.
- One branch per task, not per person. Names: `feat/...`, `fix/...`, `docs/...`
  (e.g. `feat/extract-query`, `feat/hhi-entry`, `fix/applicant-names`).
- Keep branches short-lived: a few days, then merge and delete.

```bash
git checkout main
git pull
git checkout -b feat/my-task
# ...work, small commits with clear messages...
git push -u origin feat/my-task
# open a Pull Request on GitHub, ask a teammate to review
```

Before opening the PR, bring in the latest `main`:

```bash
git fetch origin
git merge origin/main
```

## Pull Requests

- At least one teammate reviews before merging.
- Link the issue: write `Closes #12` in the description.
- Small PRs are better than big ones.

## Issues

Every task is an issue, assigned to one person. The project board shows what is in progress.

## Rules for this project

- **No data in the repo.** `data/` is git-ignored. Commit the SQL queries, not the extracts.
- **No hard-coding.** CPC codes, keywords, years, thresholds go in `config/sector.yaml`.
- **Notebooks are personal and for exploration only.** Name them `notebooks/<name>_<topic>.ipynb`
  and don't edit other people's. Code that matters moves to `src/`.
  Run `nbstripout --install` once after cloning so notebook outputs are not committed.
- **Pinned dependencies.** If you add a library, add it to `requirements.txt` with its version.
- **Never commit tokens or passwords** (GitHub token, TIP credentials).

## Working from TIP

TIP is a JupyterLab with Git built in. Clone the repo there with HTTPS and a GitHub
Personal Access Token (Settings → Developer settings → Fine-grained tokens, access only to this repo).
Do not save the token in any file inside the repo.

## Submission

```bash
git checkout main && git pull
git tag v1.0-submission
git push origin v1.0-submission
git rev-parse v1.0-submission   # hash for the title slide and the README
```
