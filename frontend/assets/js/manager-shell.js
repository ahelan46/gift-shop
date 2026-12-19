(function (window) {
  'use strict';

  const NAV_ITEMS = [
    { key: 'dashboard', href: 'index.html', icon: '🏠', label: 'Dashboard' },
    { key: 'products', href: 'products.html', icon: '📦', label: 'Products' },
    { key: 'sub-products', href: 'sub-products.html', icon: '🧩', label: 'Sub Product' },
    { key: 'categories', href: 'categories.html', icon: '🏷️', label: 'Categories' },
    { key: 'items', href: 'items.html', icon: '📥', label: 'Items' },
    { key: 'orders', href: 'orders.html', icon: '🛒', label: 'Orders' },
    { key: 'custom-orders', href: 'custom-orders.html', icon: '🎨', label: 'Custom Orders' },
    { key: 'customers', href: 'customers.html', icon: '👥', label: 'Customers' },
    { key: 'inventory', href: 'inventory.html', icon: '📊', label: 'Inventory' },
    { key: 'reviews', href: 'reviews.html', icon: '⭐', label: 'Reviews' },
    { key: 'coupons', href: 'coupons.html', icon: '🎟️', label: 'Coupons' },
    { key: 'hero-banners', href: 'hero-banners.html', icon: '🖼️', label: 'Hero Banners' },
    { key: 'footer', href: 'footer.html', icon: '🧾', label: 'Footer Settings' },
  ];

  async function initManagerShell(activeKey, pageTitle) {
    const token = window.KavsAPI.getToken('manager');
    if (!token) {
      window.location.href = 'login.html';
      return null;
    }
    try {
      const me = await window.KavsAPI.get('/api/auth/me/', 'manager');
      if (!me.user || !me.user.authenticated || !me.user.is_staff) {
        window.KavsAPI.setToken('manager', '');
        window.location.href = 'login.html';
        return null;
      }

      const sidebar = document.getElementById('mgrSidebar');
      if (sidebar) {
        sidebar.innerHTML = `
          <div style="padding:20px 16px;text-align:center;border-bottom:1px solid var(--border);">
            <div style="font-size:1.5rem;font-weight:800;letter-spacing:1.5px;color:#1D1B18;">KAVS</div>
            <div style="font-size:0.78rem;color:var(--text-muted);">Manager Studio</div>
          </div>
          <nav style="display:flex;flex-direction:column;padding:12px;gap:4px;">
            ${NAV_ITEMS.map((item) => `
              <a href="${item.href}" style="display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:8px;text-decoration:none;font-size:0.9rem;font-weight:${item.key === activeKey ? '700' : '500'};background:${item.key === activeKey ? '#1D1B18' : 'transparent'};color:${item.key === activeKey ? '#fff' : '#334155'};">
                <span>${item.icon}</span><span>${item.label}</span>
              </a>
            `).join('')}
            <hr style="border:none;border-top:1px solid var(--border);margin:8px 0;">
            <a href="../index.html" style="display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:8px;text-decoration:none;color:#A68341;font-weight:600;font-size:0.88rem;">
              <span>🛍️</span><span>View Storefront</span>
            </a>
            <button type="button" id="mgrLogoutBtn" style="display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:8px;border:none;background:#fee2e2;color:#991b1b;font-weight:600;font-size:0.88rem;cursor:pointer;text-align:left;">
              <span>🚪</span><span>Logout</span>
            </button>
          </nav>
        `;
        document.getElementById('mgrLogoutBtn').addEventListener('click', async () => {
          try { await window.KavsAPI.post('/api/auth/logout/', {}, 'manager'); } catch (_) {}
          window.KavsAPI.setToken('manager', '');
          window.location.href = 'login.html';
        });
      }

      const headerTitle = document.getElementById('mgrHeaderTitle');
      if (headerTitle && pageTitle) headerTitle.textContent = pageTitle;

      const userBadge = document.getElementById('mgrUserBadge');
      if (userBadge) userBadge.textContent = `Signed in as ${me.user.username}`;

      return me.user;
    } catch (err) {
      window.KavsAPI.setToken('manager', '');
      window.location.href = 'login.html';
      return null;
    }
  }

  window.MgrShell = {
    initManagerShell,
    api: (path, options = {}) => window.KavsAPI.request(path, Object.assign({ scope: 'manager' }, options)),
    get: (path) => window.KavsAPI.get(path, 'manager'),
    post: (path, body) => window.KavsAPI.post(path, body, 'manager'),
  };
})(window);
