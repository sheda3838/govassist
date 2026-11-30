# Working on GovAssist

## Branches

| Branch | Purpose | Who merges |
|---|---|---|
| `main` | Stable, demo-ready. Production deploys from here. | Only via PR from `dev` |
| `dev` | Integration branch. Everything lands here first. Staging deploys from here. | Via PR from feature branches |
| `feature/<area>-<short-name>` | One task per branch, e.g. `feature/backend-catalogue-api`, `feature/frontend-scaffold` | Author opens PR into `dev` |
| `fix/<short-name>` | Bug fixes, same flow as features | |

**Rules**
1. Never commit directly to `main` or `dev`.
2. Branch from the latest `dev`:
   ```bash
   git checkout dev && git pull
   git checkout -b feature/frontend-scaffold
   ```
3. Keep your branch current: `git pull origin dev` (or rebase) before opening a PR.
4. Open the PR into `dev`, put the task ID (GA-0xx) in the title, wait for green CI, and get the other developer to review.
5. Squash-merge into `dev`. At each integration checkpoint (4 Dec, 7 Dec) and before release, open a `dev` → `main` PR.

## Ownership

| Folder | Owner |
|---|---|
| `backend/`, `data/structured/`, `docs/openapi.yaml` | Zaid |
| `frontend/` | Murad |
| `data/raw/` | Murad |
| `docs/`, `.github/` | Both |

Change the other person's folder only with a heads-up. The API contract (`docs/openapi.yaml`) is how the two halves agree: change it in its own PR and tag the other developer.

## Commit messages

`GA-014: add service search endpoint` — task ID first, then what changed, in the present tense.

## Secrets

Copy `.env.example` to `.env`. Never commit `.env` or API keys.
