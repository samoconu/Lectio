# Contributing & Git Workflow Guidelines

Lectio follows a clean, trunk-based pull-request workflow inspired by Google, Stripe, and Linear engineering practices. Every change to `main` goes through a scoped feature branch, automated CI verification, and a structured Pull Request.

---

## 1. Branch Naming

Always branch off an up-to-date `main` using `<type>/<short-kebab-description>`:

- `feat/<slug>` — New user-facing capability (e.g., `feat/grade-calculator`)
- `fix/<slug>` — Bug fix (e.g., `fix/moodle-token-decoding`)
- `refactor/<slug>` — Structural code improvement with no behavior change
- `perf/<slug>` — Performance or token-efficiency improvement
- `docs/<slug>` — Documentation, architecture notes, or contributor guides
- `chore/<slug>` — Dependencies, Docker, CI, or build configuration

Never commit directly to `main`.

---

## 2. Commit Message Standard (Conventional Commits)

Format:

```text
<type>(<scope>): <imperative summary in lowercase, <= 72 chars>

<optional concise body explaining WHAT changed and WHY, not just WHICH files>
```

**Allowed types:** `feat`, `fix`, `refactor`, `perf`, `style`, `test`, `docs`, `chore`  
**Common scopes:** `api`, `web`, `ai`, `moodle`, `study`, `notifications`, `calendar`, `auth`, `docker`, `ci`

**Good example:**
```text
feat(notifications): add deduplicated Discord alerts and Today's Focus

- Add notification_settings and notification_logs tables (migration 20261228_0008)
  with unique event_key deduplication to prevent repeat pings across restarts
- Schedule 15-minute background reminder checks respecting local quiet hours
- Add deterministic Today's Focus panel on Overview excluding flashcard noise
```

**Avoid:** `update files`, `fix stuff`, `wip`, or vague titles without context.

---

## 3. Pull Requests & Merging

- **PR Title:** Must follow the same `<type>(<scope>): <clear summary>` format.
- **PR Description:** Fill out [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md) completely (Summary, Motivation, Key Changes, DB/Config impact, and Verification).
- **Merge Strategy:** Prefer **Squash and merge** into `main` so `main` retains a clean, linear, readable history where each commit corresponds to one verified PR.
- **Branch Cleanup:** Delete the feature branch after merging and fast-forward local `main`.

---

## 4. Pre-Merge Verification Gate

Before opening or merging a PR, both checks must pass locally and in GitHub Actions CI:

1. **Backend tests:** `pytest -v` (in `apps/api`)
2. **Frontend typecheck & build:** `npm run build` (in `apps/web`)
3. **Secret hygiene:** Verify `git status` contains zero `.env`, tokens, database dumps, or downloaded course files.
