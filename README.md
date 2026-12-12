# VoltStock — Inventory & Stock Management Web Application

A complete, production-ready full-stack Inventory & Stock Management platform configured for **Electronics Retail & Tech Accessories**, built with **Vue 3 (Composition API) + Tailwind CSS + Chart.js**, **Python FastAPI**, **SQLAlchemy 2.0 ORM** (SQLite for local dev, PostgreSQL-ready), and **JWT Role-Based Access Control (Admin & Staff)**.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Vue 3 (`<script setup>`), Vite, Pinia, Vue Router 4, Tailwind CSS, Chart.js (`vue-chartjs`), jsPDF + `jspdf-autotable`, Lucide Icons, Axios |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, OpenPyXL, Uvicorn |
| **Database** | SQLite (default zero-config local dev) or PostgreSQL (`DATABASE_URL`) |
| **Security** | JWT Bearer tokens (`PyJWT`), `bcrypt` password hashing, WebAuthn / FIDO2 Passkeys (`webauthn` + `@simplewebauthn/browser`), Role-Based Access Control (`admin` / `staff`) |

---

## Core Features

1. **Dashboard Overview (`/`)**: KPI cards (Total SKUs, Total Inventory Value + Retail Value, Low Stock, Out-of-Stock), Chart.js Stock Distribution by Category (Units/Value toggle), 30-day Stock-In vs. Stock-Out trend line chart, recent stock movement audit log, and quick-action triggers.
2. **Stock Items Catalog (`/items`)**: Searchable, sortable, filterable (category, supplier, stock status) paginated table with SKU/Barcode, thumbnails (URL + image file upload), cost & selling prices, quantity, reorder threshold, units (`pcs`, `box`, `kg`, `set`, `pack`, `roll`), live status badges, Add/Edit validation modal, Admin-only delete confirmation modal, and CSV export.
3. **Stock Movements & Adjustments (`/movements`)**: Dedicated transactional workflow for **Stock In**, **Stock Out** (prevents negative inventory), and **Adjustments** (signed delta `+/-` or audited physical count). Automatically updates item stock and logs timestamp, user, delta, and reason note.
4. **Categories & Suppliers Management (`/categories`, `/suppliers`)**: Full CRUD management with live SKU counts, inventory valuation rollups, and relational integrity guards (prevents deleting categories/suppliers linked to active items).
5. **Low-Stock Alerts & Reports (`/alerts`, `/reports`)**: Reorder alert panel flagging critical Out-of-Stock and Low-Stock items with supplier contact details and 1-click Quick Restock, plus filterable **Stock Valuation** and **Movement History** reports with date-range filtering and CSV exports.
6. **Print & Multi-Page A4 PDF Reports**: **Print Stock Sheet** and **Download PDF** actions on both Stock Catalog and Reports pages with a live **Print Preview** modal (A4 Landscape/Portrait), active-filter support across all matching rows, repeating column headers on every page (`jspdf-autotable` + `@media print`), `Page X of Y` footers, and grand totals on the final page only.
7. **Large-Inventory Scaling (100+ Items)**: Server-side search/sorting/filtering (`?page=1&limit=25&search=&status=low`), selectable **20 / 50 / 100** rows-per-page pagination, **Bulk CSV / Excel (`.xlsx`) Import** with template download and automatic movement logging, and dedicated local image storage (`backend/app/static/uploads`) saving only paths in the database.
8. **Team & Access Control (`/users`)**: Admin-only view to create Admin/Staff accounts and manage roles.
9. **Demo Data Management & Switching to Real Data (`/settings` → Data Management)**: Admin-only Data Management panel with live record counts and a **"Clear Beta / Sample Data"** action (requires typing `CLEAR`). Deletes all sample items, stock movements, categories, and suppliers while preserving Admin accounts intact, resets auto-increment IDs cleanly to `1` (SQLite & PostgreSQL), and opens empty onboarding states ready for manual entry or Bulk CSV/Excel Import.
10. **Passkey Authentication (`/settings` → Security & `/login`)**: WebAuthn / FIDO2 passkey support (Face ID, Touch ID, Windows Hello, Android fingerprint, security keys) via `webauthn` + `@simplewebauthn/browser`, storing credentials in `user_passkeys` with single-use cryptographic challenges, `sign_count` verification, device labeling & removal, and standard password fallback. Configured via `RP_ID` and `ORIGIN` environment variables (`localhost` / `http://localhost:5173` locally, or your production HTTPS domain).

---

## Demo Accounts (Seeded)

| Role | Email | Username | Password | Permissions |
|---|---|---|---|---|
| **Admin** | `admin@voltstock.io` | `admin` | `Admin123!` | Full CRUD on items, movements, categories, suppliers, users & deletions |
| **Staff** | `staff@voltstock.io` | `staff` | `Staff123!` | View all dashboards/reports, add/edit items, record Stock In/Out/Adjustments |

---

## Quick Start (Local Development)

### 1. Backend Setup (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seed.py --reset
# Or seed 120 sample items to test multi-page pagination & multi-page A4 PDF:
# .\.venv\Scripts\python.exe seed.py --reset --count 120
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

- API Base URL: `http://127.0.0.1:8000`
- Interactive Swagger Docs: `http://127.0.0.1:8000/docs`

*(Optional PostgreSQL)* Copy `backend/.env.example` to `backend/.env`, install `psycopg2-binary`, and set:
```env
DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/voltstock
```

### 2. Frontend Setup (Vue 3 + Vite)

Open a second terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(On macOS/Linux or PowerShell with scripts enabled, use `npm install` and `npm run dev`.)*

- Web Application: `http://localhost:5173`

### 3. Run Automated Backend Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Database Migrations (Alembic + PostgreSQL)

VoltStock uses **Alembic** so schema changes evolve safely without ever wiping live stock tables.

```powershell
cd backend
# Apply all pending migrations to the configured DATABASE_URL
.\.venv\Scripts\alembic.exe upgrade head

# Create a new migration after editing app/models.py
.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"
```

---

## Production Deployment (Docker + Gunicorn/Uvicorn + PostgreSQL)

In production (`ENVIRONMENT=production`), VoltStock automatically enforces:
- **Public `/docs`, `/redoc`, and `/openapi.json` disabled**
- **Strict CORS** (startup fails fast if `CORS_ORIGINS` is empty or contains `*`)
- **Required `JWT_SECRET`** (≥32 characters; startup fails fast if missing)
- **HTTPS Security Headers** (`Strict-Transport-Security` HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`)
- **Automatic Alembic migrations** (`alembic upgrade head`) on container boot before launching **Gunicorn + Uvicorn workers** (`backend/gunicorn.conf.py`)

### Deploy with Docker Compose

1. Copy `.env.prod.example` to `.env` and fill in your production secrets & HTTPS domain:
   ```bash
   cp .env.prod.example .env
   # Generate a strong JWT_SECRET:
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. Build and launch PostgreSQL 16, FastAPI (Gunicorn/Uvicorn), and Vue/Nginx:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   ```
3. Place a TLS terminator (Caddy, Nginx with Let's Encrypt, or Cloudflare Tunnel) in front of port `8080` forwarding HTTPS traffic (`X-Forwarded-Proto: https`) for your domain (required for WebAuthn Passkeys & HSTS).

---

## Backups & Disaster Recovery

### 1. In-App Admin Full Backups (JSON & CSV)
Admins can open **Settings → Data Management → Full Backup & Restore** to:
- **Download Full Backup (JSON)** (`voltstock-backup-YYYY-MM-DD.json`) — complete snapshot of categories, suppliers, active & archived items, and stock movements (passwords and passkey keys excluded).
- **Download Full Backup (CSV)** (`voltstock-backup-csv-YYYY-MM-DD.zip`) — multi-table CSV archive (`items.csv`, `stock_movements.csv`, `categories.csv`, `suppliers.csv`, `users.csv`).
- **Restore from JSON Backup** — atomically restores inventory tables while keeping Admin accounts and passkeys intact.

### 2. Daily Automated `pg_dump` Backups (PostgreSQL)

#### Linux Server (`cron` — Daily at 2:00 AM with 30-Day Retention)

Create `/usr/local/bin/voltstock-pg-backup.sh`:
```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/voltstock"
TIMESTAMP="$(date +%Y-%m-%d_%H-%M-%S)"
OUT_FILE="${BACKUP_DIR}/voltstock_${TIMESTAMP}.dump"

mkdir -p "${BACKUP_DIR}"

# If using Docker Compose PostgreSQL:
docker exec -t voltstock-postgres pg_dump \
  -U "${POSTGRES_USER:-voltstock}" \
  -d "${POSTGRES_DB:-voltstock}" \
  -Fc --no-owner --no-privileges > "${OUT_FILE}"

# Or for a standalone PostgreSQL host:
# pg_dump "$DATABASE_URL" -Fc --no-owner --no-privileges -f "${OUT_FILE}"

# Remove local backups older than 30 days
find "${BACKUP_DIR}" -type f -name "voltstock_*.dump" -mtime +30 -delete

# Optional off-site upload (AWS S3 / Cloudflare R2 / Backblaze B2):
# aws s3 cp "${OUT_FILE}" "s3://your-backup-bucket/voltstock/"
```

Make executable and schedule daily at 2:00 AM via `crontab -e`:
```cron
0 2 * * * /usr/local/bin/voltstock-pg-backup.sh >> /var/log/voltstock-backup.log 2>&1
```

#### Windows Server (PowerShell + Task Scheduler)
```powershell
$Stamp = Get-Date -Format "yyyy-MM-dd_HH-mm-ss"
$BackupDir = "D:\Backups\VoltStock"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$OutFile = Join-Path $BackupDir "voltstock_$Stamp.dump"

docker exec voltstock-postgres pg_dump -U voltstock -d voltstock -Fc --no-owner --no-privileges | Set-Content -Encoding Byte -Path $OutFile

# Prune backups older than 30 days
Get-ChildItem $BackupDir -Filter "voltstock_*.dump" | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Force
```

#### Restoring from a `pg_dump` Archive
```bash
# Stop backend workers during restore, then restore atomically:
docker exec -i voltstock-postgres pg_restore \
  -U voltstock -d voltstock --clean --if-exists --no-owner --no-privileges \
  < /var/backups/voltstock/voltstock_YYYY-MM-DD_HH-MM-SS.dump
```

