# Kavs Gift Studio — Separated Frontend & Backend

This repository is structured into two decoupled layers connected over REST JSON APIs + CORS:

- `backend/` — Django 6 backend (`customer`, `manager`, `api` apps, `db.sqlite3`, `media/`). Exposes JSON endpoints under `/api/` (plus backward-compatible Django SSR routes).
- `frontend/` — Standalone Plain HTML/CSS/JS application for both the Customer Storefront (`index.html`, `shop.html`, `product.html`, `build-box.html`, `cart.html`, `checkout.html`, etc.) and the Manager Dashboard (`manager/index.html`, `manager/products.html`, `manager/items.html`, `manager/sub-products.html`, `manager/footer.html`, etc.).

## Running Both Servers

1. **Start Backend** (Terminal 1, from `gift-shop/`):
   ```powershell
   .\start-backend.ps1
   ```
   Runs at `http://127.0.0.1:8000` (API base: `http://127.0.0.1:8000/api/`).

2. **Start Frontend** (Terminal 2, from `gift-shop/`):
   ```powershell
   .\start-frontend.ps1
   ```
   Open Customer Storefront at `http://127.0.0.1:5500/index.html` and Manager Dashboard at `http://127.0.0.1:5500/manager/login.html`.
