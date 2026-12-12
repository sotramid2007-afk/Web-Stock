# VoltStock Production Deployment Guide (Vercel + Render + PostgreSQL)

This guide deploys:
- **Vue 3 Frontend** (`D:\Web Stock\frontend`) → **Vercel** (Global CDN + automatic HTTPS)
- **FastAPI Backend** (`D:\Web Stock\backend`) → **Render** (Docker + Gunicorn/Uvicorn workers + auto Alembic migrations)
- **PostgreSQL 16 Database** → **Render Managed PostgreSQL**

---

## Step 1 — Push `D:\Web Stock` Safely to GitHub

1. Create a new **private** repository on GitHub (e.g., `voltstock-inventory`) without initializing a README or `.gitignore` (this project already includes both).
2. Open PowerShell in `D:\Web Stock` and initialize Git:

```powershell
cd "D:\Web Stock"
git init
git branch -M main
```

3. **Verify secrets and local artifacts are ignored** before committing:

```powershell
git status
```

Confirm that **NONE** of the following appear in `git status`:
- `.env` or `backend/.env` or `frontend/.env`
- `backend/.venv/`
- `backend/voltstock.db` (or any `*.db` / `*.sqlite`)
- `backend/__pycache__/`
- `frontend/node_modules/` or `frontend/dist/`

4. Commit and push to GitHub:

```powershell
git add .
git commit -m "Prepare VoltStock for production deployment (Render + Vercel)"
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/voltstock-inventory.git
git push -u origin main
```

---

## Step 2 — Deploy PostgreSQL + FastAPI Backend on Render

### Option A: Blueprint Deploy using `render.yaml` (Recommended)

1. Log in to [Render Dashboard](https://dashboard.render.com/) → click **New +** → **Blueprint**.
2. Connect your GitHub repository (`voltstock-inventory`). Render detects [`render.yaml`](./render.yaml) automatically and provisions:
   - **`voltstock-db`** (Managed PostgreSQL)
   - **`voltstock-api`** (Docker Web Service from `backend/Dockerfile` running `alembic upgrade head` + `gunicorn -c gunicorn.conf.py app.main:app`)
3. When prompted for unsynced environment variables (`sync: false`), enter temporary placeholders first if you haven't created the Vercel URL yet (you will update `CORS_ORIGINS`, `RP_ID`, and `ORIGIN` in Step 4 right after Vercel generates your HTTPS URL):
   - `CORS_ORIGINS` = `https://your-app-name.vercel.app`
   - `RP_ID` = `your-app-name.vercel.app`
   - `ORIGIN` = `https://your-app-name.vercel.app`
   - `INITIAL_ADMIN_USERNAME` = `admin`
   - `INITIAL_ADMIN_EMAIL` = `owner@yourdomain.com`
   - `INITIAL_ADMIN_PASSWORD` = `<strong 12+ char password>`
4. Click **Apply** and wait for `voltstock-api` to reach **Live**. Copy your Render backend URL, e.g.:
   `https://voltstock-api.onrender.com`

### Option B: Manual Render Dashboard Setup (Without `render.yaml`)

1. **Create Database:** **New +** → **PostgreSQL** → Name `voltstock-db` → copy the **Internal Database URL** (starts with `postgres://` or `postgresql://` — `app/config.py` automatically normalizes it to `postgresql+psycopg2://` for SQLAlchemy 2.0).
2. **Create Web Service:** **New +** → **Web Service** → select your GitHub repo and configure:
   - **Root Directory:** `backend`
   - **If using Docker (Recommended):**
     - **Runtime:** `Docker`
     - **Dockerfile Path:** `./Dockerfile`
     - *(Startup runs `docker-entrypoint.sh` automatically: `alembic upgrade head` → optional `create_admin.py` → `gunicorn -c gunicorn.conf.py app.main:app`)*
   - **If using Native Python 3:**
     - **Runtime:** `Python 3`
     - **Build Command:** `pip install -r requirements.txt`
     - **Pre-Deploy Command (or part of Start Command):** `alembic upgrade head`
     - **Start Command:** `alembic upgrade head && python create_admin.py && gunicorn -c gunicorn.conf.py app.main:app`
   - **Health Check Path:** `/api/health`

### Complete Render Environment Variables Table

Generate a strong `JWT_SECRET` locally in PowerShell if setting manually:
```powershell
& "D:\Web Stock\backend\.venv\Scripts\python.exe" -c "import secrets; print(secrets.token_urlsafe(48))"
```

| Variable Name | Example / Value | Required | Notes |
|---|---|---|---|
| `ENV` | `production` | Yes | Disables `/docs`, `/redoc`, `/openapi.json`; enforces HSTS & strict CORS |
| `DATABASE_URL` | `postgresql://voltstock:...@dpg-xxxx/voltstock` | Yes | Auto-linked via `render.yaml` or pasted from Render Internal Database URL |
| `JWT_SECRET` | `8fK2...` (48+ random chars) | Yes | Auto-generated in `render.yaml` (`generateValue: true`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | No | Session duration in minutes (default 8 hours) |
| `CORS_ORIGINS` | `https://voltstock.vercel.app` | Yes | Exact Vercel HTTPS origin (NO trailing slash, NO `*`) |
| `RP_ID` | `voltstock.vercel.app` | Yes | Bare hostname ONLY (no `https://`, no port, no path) for WebAuthn Passkeys |
| `RP_NAME` | `VoltStock Inventory` | No | Display name shown in Face ID / Touch ID / Windows Hello prompts |
| `ORIGIN` | `https://voltstock.vercel.app` | Yes | Exact HTTPS origin matching the browser address bar |
| `WEB_CONCURRENCY` | `2` | No | Gunicorn UvicornWorker count (use `2` on Free/Starter, `4` on Standard+) |
| `LOGIN_RATE_LIMIT_MAX` | `15` | No | Max auth attempts per IP per window |
| `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | `60` | No | Rate-limit window in seconds |
| `INITIAL_ADMIN_USERNAME` | `admin` | First boot | Creates initial Admin if zero admins exist (no demo stock inserted) |
| `INITIAL_ADMIN_EMAIL` | `owner@yourdomain.com` | First boot | Remove `INITIAL_ADMIN_*` env vars after confirming your first login |
| `INITIAL_ADMIN_PASSWORD` | `YourStrongPass!2026` | First boot | Min 8 chars; remove after first login |

> **Persistent Uploads Note:** On Render's Free tier, the container filesystem is ephemeral across redeploys. If you upload custom product photos via `/api/items/upload-image`, attach a Render **Persistent Disk** mounted at `/app/app/static/uploads` (Starter plan+) or store external image URLs (Cloudflare R2 / S3 / Cloudinary).

---

## Step 3 — Deploy Vue 3 Frontend on Vercel

1. Log in to [Vercel Dashboard](https://vercel.com/dashboard) → **Add New…** → **Project**.
2. Import your `voltstock-inventory` GitHub repository.
3. Configure **Project Settings**:
   - **Root Directory:** `frontend` *(click Edit and select `frontend`)*
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
   - *(SPA routing fallback is already configured in [`frontend/vercel.json`](./frontend/vercel.json) so refreshing `/items`, `/movements`, `/reports`, or `/settings` never returns `404`.)*
4. Add the **Environment Variable** in Vercel:

| Variable Name | Example Value | Environment |
|---|---|---|
| `VITE_API_BASE_URL` | `https://voltstock-api.onrender.com` | Production (and Preview) |

*(Do not add a trailing slash — though `api.js` also strips it defensively.)*

5. Click **Deploy**. Once finished, copy your live Vercel HTTPS URL (e.g., `https://voltstock-inventory.vercel.app` or your custom domain `https://inventory.yourdomain.com`).

---

## Step 4 — Finalize Render Origin & Passkey Domain Match

1. Go back to **Render Dashboard → `voltstock-api` → Environment**.
2. Update these three variables to match your **exact** live Vercel URL:
   - `CORS_ORIGINS` = `https://voltstock-inventory.vercel.app` *(or `https://inventory.yourdomain.com` if using a custom domain)*
   - `RP_ID` = `voltstock-inventory.vercel.app` *(bare domain only — no `https://`)*
   - `ORIGIN` = `https://voltstock-inventory.vercel.app`
3. Click **Save Changes** (Render automatically redeploys with zero downtime).
4. *(Optional custom domain)* If you attach a custom domain on Vercel later (e.g., `inventory.yourdomain.com`), update `CORS_ORIGINS`, `RP_ID`, and `ORIGIN` on Render to that custom domain so Passkeys remain bound to your real business domain.

---

## Step 5 — Live Production Verification Checklist

Run through each check on your live HTTPS URL:

### 1. Database Connection & Production Hardening
- Open `https://voltstock-api.onrender.com/api/health` in your browser:
  - Expected: `{"status":"ok","service":"VoltStock Inventory API","version":"1.0.0","environment":"production"}`
- Open `https://voltstock-api.onrender.com/docs` and `/redoc`:
  - Expected: **`404 Not Found`** (confirms public Swagger docs are disabled under `ENV=production`).
- Inspect response headers in DevTools → Network:
  - Expected: `strict-transport-security: max-age=31536000; includeSubDomains; preload`, `x-content-type-options: nosniff`, `x-frame-options: DENY`.

### 2. SPA Routing & Admin Login (PostgreSQL Live Check)
- Visit `https://voltstock-inventory.vercel.app` and sign in with your `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD`.
- Open **Categories** → add 1 real category; open **Suppliers** → add 1 real supplier; open **Stock Catalog** (`/items`) → add 1 item or upload a CSV via **Bulk Import**.
- Press **F5 / Refresh** while on `/items`, `/reports`, and `/settings`:
  - Expected: Page reloads cleanly (`200 OK`, zero `404` errors, data persists from Render PostgreSQL).
- After confirming Admin login works, remove `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_USERNAME`, and `INITIAL_ADMIN_PASSWORD` from Render Environment Variables.

### 3. Passkey (WebAuthn / FIDO2) Verification on Live HTTPS
- Sign in on your live HTTPS domain → go to **Settings → Security**.
- Verify the green banner: *"WebAuthn / FIDO2 passkeys are supported on this browser and device."*
- Click **Add a Passkey**, label your device (e.g., `"My iPhone"` or `"Office PC"`), and approve the Face ID / Touch ID / Windows Hello biometric prompt.
- Confirm the device appears in **Registered Passkey Devices** with `Sign count: 0`.
- Click **Sign Out** → on the Login screen, click **Sign in with Passkey** → approve the biometric prompt.
- Return to **Settings → Security** and confirm you are signed in and `Sign count` updated (or login succeeded cleanly with a valid JWT).

### 4. Multi-Page A4 PDF Export & Print Preview Verification
- Navigate to **Stock Catalog** (`/items`) or **Reports** (`/reports`).
- Apply any filter (e.g., select a Category or `Low Stock` status) and click **Print Stock Sheet** or **Download PDF**.
- Verify the **Print Preview** modal displays the header, applied filters, all 9 columns, and grand totals.
- Click **Download A4 PDF** and open the downloaded `.pdf`: confirm clean A4 formatting, repeating table headers across pages, `Page X of Y` footer, and grand totals on the final page.

### 5. Backup Verification
- Go to **Settings → Data Management** → click **Download Full Backup (JSON)** and **Download Full Backup (CSV)** to verify full database exports download cleanly.
