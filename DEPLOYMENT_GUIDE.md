# Deployment Guide (Neon + Zoho Catalyst AppSail + Vercel)

## 1. Database — Neon PostgreSQL
1. Use your Neon project at https://console.neon.tech (already configured in `.neon` / `neon.ts`).
2. Copy the PostgreSQL connection string (`postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`).
3. Before deploying a backend change with new migrations, run them against Neon once:
   ```powershell
   $env:DATABASE_URL="postgresql://..."
   .\myvenv\Scripts\python.exe backend\manage.py migrate
   .\myvenv\Scripts\python.exe backend\manage.py reset_db_sequences
   ```

## 2. Backend — Zoho Catalyst AppSail (`backend/`)

Catalyst project details:
- **Org ID:** `60101820084` (`Jeevananth`, India DC `.in`)
- **Project ID:** `114515000000018001` (`giftshop`)
- **Service Name:** `kavs-gift-studio-backend`
- **Stack:** `python_3_12` (512 MB RAM, `catalyst_auth: false`)
- **Live Development URL:** `https://kavs-gift-studio-backend-50049308824.development.catalystappsail.in`
- **Expected Production URL:** `https://kavs-gift-studio-backend-50049308824.catalystappsail.in`

### A. Re-authenticate Catalyst CLI & Initialize Project
```powershell
catalyst.cmd login --force
catalyst.cmd init --org 60101820084 --project 114515000000018001
```

### B. Bundle Linux Python 3.12 Dependencies & Static Files
Catalyst AppSail Python managed runtimes load bundled dependencies from `backend/lib/` (via `PYTHONPATH` in `backend/start-catalyst.sh`). Because AppSail runs Linux x86-64, install Linux wheels before deploying:
```powershell
.\myvenv\Scripts\python.exe -m pip install --platform manylinux_2_28_x86_64 --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 --implementation cp --python-version 3.12 --only-binary=:all: -r backend\requirements.txt -t backend\lib
.\myvenv\Scripts\python.exe backend\manage.py collectstatic --noinput
```

### C. Deploy to Catalyst AppSail (Standalone — Recommended)
Using standalone deploy keeps secrets safe inside the Catalyst Console (they are **not** wiped on redeploy and **not** committed to `app-config.json`):
```powershell
catalyst.cmd deploy appsail `
  --name kavs-gift-studio-backend `
  --build-path "D:\Desktop\back\gift4\gift-shop\backend" `
  --stack python_3_12 `
  --command "bash start-catalyst.sh"
```

> **Important:** Always pass an **absolute path** to `--build-path`. Do **not** set `build_path` to `"/"`.
> **10-second port binding:** `start-catalyst.sh` binds Gunicorn directly to `X_ZOHO_CATALYST_LISTEN_PORT` immediately so Catalyst does not kill the instance during cold start.

### D. Configure Environment Variables in Catalyst Console
Go to **Catalyst Console → giftshop → AppSail → kavs-gift-studio-backend → Configuration → Environment Variables** and set:
- `DEBUG`: `False`
- `SECRET_KEY`: generate a strong random secret string
- `DATABASE_URL`: your Neon PostgreSQL connection string (`sslmode=require`)
- `IMAGEKIT_PRIVATE_KEY`: your ImageKit private key (`private_...`)
- `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET`: your Razorpay API keys
- `FRONTEND_URL`: `https://kavs-gift-studio.vercel.app`
- `CORS_ALLOWED_ORIGINS`: only needed if using a custom frontend domain (`*.vercel.app` is already allowed)

Set the AppSail **Health Check Path** to `/api/health/`.

> **Note on CORS:** Do **not** enable the CORS domain toggle in Catalyst Authorized Domains if Django's `ApiCorsMiddleware` is active — both injecting `Access-Control-Allow-Origin` causes duplicate-header errors in browsers. Let either Django handle CORS **or** remove `ApiCorsMiddleware` if enabling Catalyst platform CORS.

### E. Alternative: Docker Deploy
If deploying via Docker (requires Docker Desktop on Linux AMD64):
```powershell
docker build -t kavs-gift-studio-backend:latest .\backend
catalyst.cmd deploy appsail --name kavs-gift-studio-backend --source docker://kavs-gift-studio-backend:latest --port 8000
```

## 3. Frontend — Vercel (`frontend/`)
1. Deploy the `frontend/` directory to Vercel (Root Directory: `frontend`, Framework Preset: `Other` / static).
2. Live domain: `https://kavs-gift-studio.vercel.app`
3. Both `frontend/vercel.json` (rewrites `/api/*` and `/media/*`) and `frontend/assets/js/api.js` (`PRODUCTION_API_BASE`) point to:
   `https://kavs-gift-studio-backend-50049308824.development.catalystappsail.in`
4. When you promote Catalyst AppSail to **Production** (or if the assigned AppSail URL differs), update that URL in both `frontend/vercel.json` and `frontend/assets/js/api.js`, then redeploy Vercel.
