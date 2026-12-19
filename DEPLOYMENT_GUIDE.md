# Deployment Guide (Neon + Render + Vercel)

## 1. Database — Neon PostgreSQL
1. Create a free Neon project at https://console.neon.tech.
2. Copy the PostgreSQL connection string (`postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require`).

## 2. Backend — Render (`backend/`)
1. Connect `https://github.com/ahelan46/gift-shop` on Render (`New` -> `Blueprint` or `Web Service`).
   - Root Directory: `backend`
   - Build Command: `./build.sh`
   - Start Command: `gunicorn gf.wsgi:application --bind 0.0.0.0:$PORT`
   - Health Check Path: `/api/health/`
2. Add Environment Variables on Render:
   - `DEBUG`: `False`
   - `SECRET_KEY`: generate a random secret string
   - `DATABASE_URL`: your Neon connection string
   - `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET`: (optional) your Razorpay keys
3. Once deployed, note your Render URL (e.g. `https://kavs-gift-studio-backend.onrender.com`).
4. If your Render URL differs from `https://kavs-gift-studio-backend.onrender.com`, update `frontend/vercel.json` destinations to match it before deploying Vercel.

## 3. Frontend — Vercel (`frontend/`)
1. Deploy the `frontend/` directory to Vercel (Root Directory: `frontend`, Framework Preset: `Other` / static).
2. `frontend/vercel.json` rewrites `/api/*` and `/media/*` directly to your Render backend, and `*.vercel.app` origins are also allowed by CORS on Django.
