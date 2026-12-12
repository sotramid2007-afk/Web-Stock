# VoltStock Production Deployment Guide (Neon + Render + Vercel)

This guide deploys the `D:\Web Stock` monorepo across three managed platforms:
- **Database & Product Image Storage** → **Neon** (Pooled PostgreSQL `DATABASE_URL`, Direct `DIRECT_URL` for Alembic, + S3-compatible Neon Object Storage via `boto3`)
- **FastAPI Backend (`backend/`)** → **Render** (Docker + Gunicorn/Uvicorn workers + automatic `alembic upgrade head`)
- **Vue 3 Frontend (`frontend/`)** → **Vercel** (Global CDN + automatic HTTPS + SPA rewrites)

---

## Step 1 — Push `D:\Web Stock` Safely to GitHub

1. Create a new **private** GitHub repository (e.g., `voltstock-inventory`) with **no** default README or `.gitignore`.
2. In PowerShell at `D:\Web Stock`:

```powershell
cd "D:\Web Stock"
git init
git branch -M main
git status
```

Confirm `.gitignore` hides `.env`, `backend/.venv/`, `backend/voltstock.db`, `__pycache__/`, `frontend/node_modules/`, and `frontend/dist/`.

3. Commit and push:

```powershell
git add .
git commit -m "Deploy-ready VoltStock monorepo (Neon + Render + Vercel)"
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/voltstock-inventory.git
git push -u origin main
```

---

## Step 2 — Create Neon PostgreSQL & Object Storage

1. Log in to [Neon Console](https://console.neon.tech/) → create a new project (e.g., `voltstock-prod`).
2. Copy **two** PostgreSQL connection strings from **Connection Details**:
   - **Pooled connection** (hostname includes `-pooler`) → use for `DATABASE_URL` (runtime API uses `pool_pre_ping=True` and `pool_recycle=280` to survive Neon scale-to-zero pauses seamlessly).
   - **Direct connection** (unpooled hostname) → use for `DIRECT_URL` (used automatically by `alembic/env.py` for DDL schema migrations).
3. *(Optional for uploaded product images)* Create an S3-compatible bucket in **Neon Object Storage** (or Cloudflare R2 / AWS S3) and note:
   - `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_REGION` (`auto`), and `S3_PUBLIC_BASE_URL`.
   - *(If left blank, uploads fall back cleanly to local `backend/app/static/uploads/`.)*

---

## Step 3 — Deploy FastAPI Backend on Render

### Option A: Blueprint Deploy (`render.yaml` — Recommended)
1. Open [Render Dashboard](https://dashboard.render.com/) → **New +** → **Blueprint** → select your GitHub repo.
2. Render reads [`render.yaml`](./render.yaml) (`rootDir: backend`, Docker runtime, `healthCheckPath: /health`, auto-generated `JWT_SECRET`).
3. Fill in the prompted environment variables below and click **Apply**.

### Option B: Manual Render Web Service
- **Root Directory:** `backend`
- **Runtime:** `Docker` (`./Dockerfile`) — *or* **Python 3** with:
  - **Build Command:** `pip install -r requirements.txt`
  - **Start Command:** `alembic upgrade head && python create_admin.py && gunicorn -c gunicorn.conf.py app.main:app`
- **Health Check Path:** `/health`

### Render Environment Variables Table

| Variable Name | Example Value | Required | Notes |
|---|---|---|---|
| `ENV` | `production` | Yes | Disables `/docs`, `/redoc`, `/openapi.json`; enforces HSTS & strict CORS |
| `DATABASE_URL` | `postgresql://user:pass@ep-xxx-pooler.aws.neon.tech/neondb?sslmode=require` | Yes | Neon **pooled** URL (`postgres://` auto-normalized to `postgresql+psycopg2://`) |
| `DIRECT_URL` | `postgresql://user:pass@ep-xxx.aws.neon.tech/neondb?sslmode=require` | Yes | Neon **direct** URL for `alembic upgrade head` |
| `JWT_SECRET` | `<48+ random chars>` | Yes | Auto-generated in `render.yaml` or via `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `FRONTEND_ORIGIN` | `https://voltstock.vercel.app` | Yes | Exact Vercel HTTPS URL (no trailing slash, no `*`) — wires BOTH CORS and WebAuthn Passkeys |
| `RP_ID` | `voltstock.vercel.app` | Yes | Bare hostname ONLY (no `https://`, no port) for Passkeys |
| `RP_NAME` | `VoltStock Inventory` | No | Label shown in biometric prompts |
| `S3_ENDPOINT_URL` | `https://storage.neon.tech` | Recommended | S3-compatible Neon Object Storage endpoint |
| `S3_BUCKET` | `voltstock-images` | Recommended | Bucket name for uploaded SKU photos |
| `S3_ACCESS_KEY_ID` | `<key-id>` | Recommended | Object storage access key |
| `S3_SECRET_ACCESS_KEY` | `<secret>` | Recommended | Object storage secret key |
| `S3_REGION` | `auto` | No | Region identifier |
| `S3_PUBLIC_BASE_URL` | `https://pub-xxxx.storage.neon.tech` | Recommended | Public CDN/bucket URL prefix stored in `items.image_url` |
| `WEB_CONCURRENCY` | `2` | No | Gunicorn UvicornWorker count |
| `INITIAL_ADMIN_USERNAME` | `admin` | First boot | Creates initial Admin if zero admins exist (zero demo items) |
| `INITIAL_ADMIN_EMAIL` | `owner@yourdomain.com` | First boot | Remove `INITIAL_ADMIN_*` after first login |
| `INITIAL_ADMIN_PASSWORD` | `StrongPass!2026` | First boot | Min 8 chars; remove after first login |

Copy your live Render backend URL once deployed, e.g. `https://voltstock-api.onrender.com`.

---

## Step 4 — Deploy Vue 3 Frontend on Vercel

1. Open [Vercel Dashboard](https://vercel.com/dashboard) → **Add New…** → **Project** → import `voltstock-inventory`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - *(SPA fallback is automatic via [`frontend/vercel.json`](./frontend/vercel.json).)*
3. Set the Vercel Environment Variable:

| Variable Name | Example Value |
|---|---|
| `VITE_API_BASE_URL` | `https://voltstock-api.onrender.com` |

4. Deploy and copy your live Vercel HTTPS URL (e.g., `https://voltstock-inventory.vercel.app`), then update `FRONTEND_ORIGIN` and `RP_ID` on Render to match it exactly.

---

## Step 5 — Live Production Verification Checklist

1. **Neon Database & Health Probe:** Open `https://voltstock-api.onrender.com/health` → expect `200 OK` with `{"status":"ok","database":"connected","storage":"s3",...}`.
2. **Production Docs Lockdown:** Open `/docs` and `/redoc` on Render → expect **`404 Not Found`**.
3. **SPA Refresh Safety:** Sign in on Vercel, open `/items`, `/reports`, and `/settings`, press **F5** → expect `200 OK` (no `404`).
4. **S3 Image Upload:** Add an item and upload a `.png` / `.jpg` photo → confirm `image_url` resolves from your `S3_PUBLIC_BASE_URL`.
5. **Passkeys (WebAuthn):** Register a device in **Settings → Security**, sign out, and log back in via **Sign in with Passkey** using Face ID / Touch ID / Windows Hello.
6. **Multi-Page A4 PDF Export:** Open **Stock Catalog** → click **Print Stock Sheet** or **Download PDF** → verify A4 header, repeating table headers, `Page X of Y`, and final-page grand totals.
7. **Cleanup First-Boot Env Vars:** Remove `INITIAL_ADMIN_*` variables from Render after confirming Admin sign-in.
