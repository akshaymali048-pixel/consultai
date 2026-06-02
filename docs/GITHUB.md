# Deploy ConsultAI via GitHub

GitHub hosts your **code and CI**; the live app runs on a host connected to that repo (Render, Railway, or your own server pulling GHCR images).

## Step 1 — Push the repo to GitHub

From the project root (PowerShell):

```powershell
git init
git branch -M main
git add .
git status   # confirm .env files are NOT listed
git commit -m "Initial commit: ConsultAI multi-agent platform"
```

Create an empty repo on [github.com/new](https://github.com/new) (no README/license — you already have them).

```powershell
git remote add origin https://github.com/YOUR_USERNAME/consultai.git
git push -u origin main
```

> **Security:** `.env` and `backend/.env` are gitignored. Set API keys only in GitHub **Secrets** or your host’s env UI — never commit them.

## Step 2 — CI on every push

Workflow [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on `main`:

- Backend: `pytest` (stub LLM mode)
- Frontend: `npm ci` + `npm run build`

Check **Actions** tab on GitHub after the first push.

## Step 3 — Publish Docker images (optional)

Workflow [`.github/workflows/docker-publish.yml`](../.github/workflows/docker-publish.yml) builds and pushes to **GitHub Container Registry**:

| Image | Use |
|-------|-----|
| `ghcr.io/<you>/consultai-api` | FastAPI |
| `ghcr.io/<you>/consultai-worker` | LangGraph worker |
| `ghcr.io/<you>/consultai-web` | Next.js UI |

**Repository variable** (Settings → Secrets and variables → Actions → Variables):

| Name | Example |
|------|---------|
| `NEXT_PUBLIC_API_URL` | `https://consultai-api.onrender.com/v1` |

Make packages public: GitHub → Packages → package → Package settings → Change visibility (or use `GITHUB_TOKEN` with `packages: write` from Actions).

## Step 4 — Live deploy from GitHub (recommended: Render)

1. Push to GitHub (Step 1).
2. [Render](https://render.com) → **New** → **Blueprint**.
3. Connect your GitHub repo; Render reads [`render.yaml`](../render.yaml).
4. In the Render dashboard, set:
   - `OPENAI_API_KEY`
   - `CORS_ORIGINS` — e.g. `["https://consultai-web.onrender.com"]`
   - `NEXT_PUBLIC_API_URL` — your API URL + `/v1`, e.g. `https://consultai-api.onrender.com/v1`
5. Deploy. Run migrations once on the API service shell:

   ```bash
   alembic upgrade head
   ```

Free tier notes: services sleep when idle; worker + API + Postgres + Redis may need a paid plan for reliable demos.

## Step 5 — GitHub Secrets (for custom Actions deploy)

If you add a deploy hook workflow later:

| Secret | Purpose |
|--------|---------|
| `OPENAI_API_KEY` | LLM runs |
| `JWT_SECRET_KEY` | 32+ char random string |
| `RENDER_DEPLOY_HOOK_URL` | Optional Render redeploy URL |

Add under **Settings → Secrets and variables → Actions**.

## What GitHub does *not* host

- PostgreSQL, Redis, and the worker are not available on **GitHub Pages** (static only).
- Use Render/Railway/Fly, or pull GHCR images on a VPS.

## Quick checklist

- [ ] Repo on GitHub, `.env` not committed
- [ ] CI workflow green
- [ ] `NEXT_PUBLIC_API_URL` matches public API URL
- [ ] `CORS_ORIGINS` includes your web origin
- [ ] Migrations applied (`alembic upgrade head`)
- [ ] Worker service running

## Related

- [DEPLOYMENT.md](DEPLOYMENT.md) — Docker Compose local/prod
- [RUNBOOK.md](RUNBOOK.md) — operations
