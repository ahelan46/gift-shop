(function (window) {
  'use strict';

  function ensureManagerHead() {
    if (!document.querySelector('link[href*="font-awesome"]')) {
      const fa = document.createElement('link');
      fa.rel = 'stylesheet';
      fa.href = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css';
      document.head.appendChild(fa);
    }
    if (!document.querySelector('link[href*="Poppins"]')) {
      const gf = document.createElement('link');
      gf.rel = 'stylesheet';
      gf.href = 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Poppins:wght@600;700;800&display=swap';
      document.head.appendChild(gf);
    }
  }

  async function initManagerShell(activeKey, pageTitle) {
    ensureManagerHead();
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

      const { escapeHtml } = window.KavsAPI;
      const username = me.user.username || 'Admin';
      const initial = username.charAt(0).toUpperCase();
      const titleName = username.charAt(0).toUpperCase() + username.slice(1);
      const urlStatus = new URLSearchParams(window.location.search).get('status') || '';

      const sidebar = document.getElementById('mgrSidebar');
      if (sidebar) {
        // Upgrade legacy grid shell into original .mgr-shell + .mgr-main + .mgr-topbar + .mgr-content
        const outer = sidebar.parentElement;
        if (outer && !outer.classList.contains('mgr-shell')) {
          outer.className = 'mgr-shell';
          outer.removeAttribute('style');
        }
        sidebar.className = 'mgr-sidebar';
        sidebar.removeAttribute('style');

        const rightPane = sidebar.nextElementSibling;
        if (rightPane && !rightPane.classList.contains('mgr-main')) {
          rightPane.className = 'mgr-main';
          rightPane.removeAttribute('style');

          const existingInner = Array.from(rightPane.children);
          const topbar = document.createElement('header');
          topbar.className = 'mgr-topbar';
          topbar.innerHTML = `
            <div class="mgr-topbar-title">
              <i class="fa fa-bars" id="menuToggle" style="cursor:pointer;font-size:1.25rem;"></i>
              <div style="display:flex;align-items:baseline;gap:8px;">
                <span style="background:linear-gradient(135deg, var(--purple), var(--gold));-webkit-background-clip:text;-webkit-text-fill-color:transparent;">Kavs Gift Studio</span>
                <span style="font-size:0.75rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:1.5px;font-weight:700;">Manager</span>
              </div>
            </div>
            <div class="mgr-topbar-actions">
              <div class="mgr-admin-badge" id="adminBadge" style="position:relative;">
                <div style="display:flex;align-items:center;gap:10px;">
                  <div class="mgr-admin-avatar">${escapeHtml(initial)}</div>
                  <span class="mgr-admin-name">${escapeHtml(titleName)}</span>
                </div>
                <div class="profile-menu" id="profileMenu">
                  <div class="profile-info">
                    <div class="mgr-admin-avatar" style="margin:0 auto 8px;width:40px;height:40px;font-size:1.1rem;">${escapeHtml(initial)}</div>
                    <p><strong>${escapeHtml(titleName)}</strong></p>
                  </div>
                  <a href="../index.html" target="_blank">🌐 View Store</a>
                  <a href="#logout" class="logout js-mgr-logout">🚪 Logout</a>
                </div>
              </div>
            </div>
          `;

          const contentWrap = document.createElement('div');
          contentWrap.className = 'mgr-content';
          existingInner.forEach((node) => contentWrap.appendChild(node));

          rightPane.innerHTML = '';
          rightPane.appendChild(topbar);
          rightPane.appendChild(contentWrap);
        }

        sidebar.innerHTML = `
          <div class="mgr-sidebar-logo">
            <div class="logo-text" style="font-size:2.2rem;font-weight:800;text-align:center;width:100%;letter-spacing:1px;color:var(--purple);">KAVS</div>
            <div class="logo-subtext">Kavs Studio</div>
          </div>
          <nav class="mgr-nav">
            <a href="index.html" title="Dashboard" class="mgr-nav-item ${activeKey === 'dashboard' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">🏠</span> <span class="text">Dashboard</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>

            <div class="mgr-nav-section">Catalogue</div>
            <a href="products.html" title="Products" class="mgr-nav-item ${activeKey === 'products' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">📦</span> <span class="text">Products</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <div class="mgr-nav-sub">
              <a href="sub-products.html" class="mgr-nav-item ${activeKey === 'sub-products' ? 'active' : ''}">Sub Product</a>
              <a href="categories.html" class="mgr-nav-item ${activeKey === 'categories' ? 'active' : ''}">Categories</a>
              <a href="items.html" class="mgr-nav-item ${activeKey === 'items' ? 'active' : ''}">Items</a>
            </div>

            <div class="mgr-nav-section">Orders</div>
            <a href="orders.html" title="All Orders" class="mgr-nav-item ${activeKey === 'orders' && !urlStatus ? 'active' : ''}">
              <div class="icon-text"><span class="icon">🛒</span> <span class="text">All Orders</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <div class="mgr-nav-sub">
              <a href="orders.html?status=Order+Confirmed" class="mgr-nav-item ${activeKey === 'orders' && urlStatus === 'Order Confirmed' ? 'active' : ''}">Pending</a>
              <a href="orders.html?status=Customization+Started" class="mgr-nav-item ${activeKey === 'orders' && urlStatus === 'Customization Started' ? 'active' : ''}">Processing</a>
              <a href="orders.html?status=Delivered" class="mgr-nav-item ${activeKey === 'orders' && urlStatus === 'Delivered' ? 'active' : ''}">Completed</a>
            </div>
            <a href="custom-orders.html" title="Custom Orders" class="mgr-nav-item ${activeKey === 'custom-orders' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">🎨</span> <span class="text">Custom Orders</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>

            <div class="mgr-nav-section">Business</div>
            <a href="customers.html" title="Customers" class="mgr-nav-item ${activeKey === 'customers' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">👥</span> <span class="text">Customers</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="inventory.html" title="Inventory" class="mgr-nav-item ${activeKey === 'inventory' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">📦</span> <span class="text">Inventory</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="reviews.html" title="Reviews" class="mgr-nav-item ${activeKey === 'reviews' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">⭐</span> <span class="text">Reviews</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="coupons.html" title="Coupons" class="mgr-nav-item ${activeKey === 'coupons' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">🎁</span> <span class="text">Coupons</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="hero-banners.html" title="Hero Banners" class="mgr-nav-item ${activeKey === 'hero-banners' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">🖼️</span> <span class="text">Hero Banners</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="footer.html" title="Footer Edit" class="mgr-nav-item ${activeKey === 'footer' ? 'active' : ''}">
              <div class="icon-text"><span class="icon">📋</span> <span class="text">Footer Edit</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>

            <div class="mgr-nav-section">Account</div>
            <a href="../index.html" class="mgr-nav-item" title="View Store" target="_blank">
              <div class="icon-text"><span class="icon">🌐</span> <span class="text">View Store</span></div>
              <i class="fa fa-chevron-right chevron"></i>
            </a>
            <a href="#logout" class="mgr-nav-item js-mgr-logout" title="Logout" style="color:var(--danger);">
              <div class="icon-text"><span class="icon">🚪</span> <span class="text">Logout</span></div>
            </a>
          </nav>
        `;

        const menuToggle = document.getElementById('menuToggle');
        if (menuToggle) {
          menuToggle.addEventListener('click', () => {
            const mainEl = document.querySelector('.mgr-main');
            if (window.innerWidth <= 768) {
              sidebar.classList.toggle('show');
            } else {
              sidebar.classList.toggle('collapsed');
              if (mainEl) mainEl.classList.toggle('full');
            }
          });
        }

        const adminBadge = document.getElementById('adminBadge');
        const profileMenu = document.getElementById('profileMenu');
        if (adminBadge && profileMenu) {
          adminBadge.addEventListener('click', (e) => {
            e.stopPropagation();
            profileMenu.style.display = profileMenu.style.display === 'block' ? 'none' : 'block';
          });
          window.addEventListener('click', (e) => {
            if (!adminBadge.contains(e.target)) {
              profileMenu.style.display = 'none';
            }
          });
        }

        document.querySelectorAll('.js-mgr-logout').forEach((btn) => {
          btn.addEventListener('click', async (e) => {
            e.preventDefault();
            try { await window.KavsAPI.post('/api/auth/logout/', {}, 'manager'); } catch (_) {}
            window.KavsAPI.setToken('manager', '');
            window.location.href = 'login.html';
          });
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
