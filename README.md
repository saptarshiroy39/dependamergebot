<h1 align="center">
  <img src="./frontend/public/dependamergebot.svg" alt="⚡" width="64">
  <br>
  <b>dependamergebot</b>
</h1>

<p align="center">
  <a href="https://github.com/apps/dependamergebot"><b>dependamergebot</b></a> is a zero-YAML <b>GitHub App</b> that automatically merges open <code>dependabot[bot]</code> pull requests after a custom per-repo <b>DD-HH-MM-SS</b> delay. Built with a <a href="https://nextjs.org"><b>Next.js</b></a> frontend, a <a href="https://fastapi.tiangolo.com"><b>FastAPI</b></a> backend, and <a href="https://neon.tech"><b>Neon Postgres</b></a> — no workflow files required in target repositories.
</p>

<p align="center">
  <a href="https://github.com/saptarshiroy39/dependamergebot">
    <img alt="Version" src="https://img.shields.io/badge/version-v0.1.0-emerald">
  </a>
  <a href="https://github.com/saptarshiroy39/dependamergebot/blob/main/LICENSE">
    <img alt="GitHub License" src="https://img.shields.io/github/license/saptarshiroy39/dependamergebot?color=crimson">
  </a>
</p>

---

## ✳️ _Features_

| FEATURE | DESCRIPTION | STATUS |
| :---: | :---: | :---: |
| **Zero-YAML Setup** | Install the GitHub App — no `.github/workflows` needed | ✅ Supported |
| **Per-Repo Delay** | Custom `DD-HH-MM-SS` delay per repository (default `03-00-00-00`) | ✅ Supported |
| **Old PR Fast-Merge** | PRs opened before install merge on the next `00:00 UTC` run | ✅ Supported |
| **Smart Fallback** | Tries preferred method, then `squash` → `merge` → `rebase` on HTTP `405` | ✅ Supported |
| **CI Check Guard** | Verifies `mergeable_state == "clean"`, check runs, and commit statuses | ✅ Supported |
| **Pause / Resume** | Toggle auto-merge per repo with one switch | ✅ Supported |

---

## ✳️ _Architecture_

| # | COMPONENT | DESCRIPTION | STACK |
| :---: | :---: | :---: | :---: |
| 1️⃣ | **Frontend** | Minimal settings UI with repo selector & OTP delay boxes | **_TypeScript_**, **_Next.js_**, **_Tailwind CSS_**, **_Zod_**, **_Vercel_** |
| 2️⃣ | **Backend** | OAuth setup, settings API & daily Dependabot scanner | **_Python 3.15_**, **_FastAPI_**, **_PyGithub_**, **_PyJWT_**, **_sizelib_** |
| 3️⃣ | **Database** | Single `repo_settings` table storing per-repo rules | **_PostgreSQL_**, **_Neon_**, **_psycopg 3_** |
| 4️⃣ | **Scheduler** | Calls `GET /api/cron` daily at `00:00 UTC` with `CRON_SECRET` | **_Vercel Cron Jobs_** |

---

## ✳️ _Database Schema_

```sql
CREATE TABLE IF NOT EXISTS repo_settings (
    repo_id BIGINT PRIMARY KEY,
    installation_id BIGINT NOT NULL,
    repo_full_name TEXT NOT NULL,
    merge_after_seconds INTEGER NOT NULL DEFAULT 259200
        CHECK (merge_after_seconds BETWEEN 0 AND 8639999),
    merge_method VARCHAR(10) NOT NULL DEFAULT 'squash'
        CHECK (merge_method IN ('squash', 'merge', 'rebase')),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_repo_settings_installation
    ON repo_settings (installation_id);
```

---

## ✳️ _Setup_

▶️ **`1. Neon Postgres`** — Run [`schema.sql`](./schema.sql) in Neon's SQL Editor and copy the **pooled** connection string (`-pooler`, `?sslmode=require`) as `DATABASE_URL`.

▶️ **`2. Backend (FastAPI Cloud)`** — Deploy `./backend` with [`uv`](https://docs.astral.sh/uv/) and set the environment variables from [`backend/.env.example`](./backend/.env.example) (`DATABASE_URL`, `GITHUB_APP_ID`, `GITHUB_PRIVATE_KEY`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `CRON_SECRET`, `FRONTEND_URL`):

```powershell
cd backend
uv sync
uv run fastapi deploy
```

▶️ **`3. Frontend (Vercel)`** — Import this repo on Vercel with **Root Directory = `frontend`**, and set:

| VARIABLE | VALUE |
| :---: | :---: |
| `BACKEND_URL` | Your FastAPI Cloud URL (`https://<app>.fastapicloud.dev`) |
| `CRON_SECRET` | Same secret configured on the backend |
| `NEXT_PUBLIC_APP_SLUG` | `dependamergebot` |

▶️ **`4. GitHub App Settings`**

| SETTING | VALUE |
| :---: | :---: |
| **Callback URL** | `https://dependamergebot.saptarshiroy.com/api/callback` |
| **Setup URL** | `https://dependamergebot.saptarshiroy.com/api/setup` (_Redirect on update_ checked) |
| **Webhook** | Inactive |
| **Repository Permissions** | `Contents: Read & write`, `Pull requests: Read & write`, `Metadata: Read-only` |
| **Installable By** | Any account |

---

## ✳️ _Local Development_

```powershell
# Backend
cd backend
uv sync
uv run --env-file .env uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
pnpm install
pnpm dev
```

---

<p align="center">
  Made with 🤖 by <a href="https://saptarshiroy.com">Saptarshi Roy</a>
</p>
