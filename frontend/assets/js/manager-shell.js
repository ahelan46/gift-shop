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
    if (!document.getElementById('mgrDrawerSharedStyles')) {
      const style = document.createElement('style');
      style.id = 'mgrDrawerSharedStyles';
      style.textContent = `
        /* Right-side full-height slide-over drawers */
        .drawer-overlay {
          position: fixed; top: 0; left: 0; width: 100%; height: 100%;
          background: rgba(15, 23, 42, 0.45); z-index: 9998;
          opacity: 0; pointer-events: none; transition: opacity 0.3s ease;
        }
        .drawer-overlay.active, .drawer-overlay.open { opacity: 1; pointer-events: auto; }
        .drawer-panel, .category-drawer {
          position: fixed; top: 0; right: -520px; width: 100%; max-width: 500px; height: 100vh;
          background: #ffffff; z-index: 9999; box-shadow: -8px 0 30px rgba(0, 0, 0, 0.14);
          display: flex; flex-direction: column;
          transition: right 0.35s cubic-bezier(0.16, 1, 0.3, 1);
        }
        .category-drawer { max-width: 440px; }
        .drawer-panel.active, .category-drawer.open { right: 0; }
        .drawer-header {
          padding: 18px 24px; border-bottom: 1px solid #f0e8ff;
          display: flex; align-items: center; justify-content: space-between;
          background: #fbf9ff; flex-shrink: 0;
        }
        .drawer-header h3 { font-size: 1.05rem; font-weight: 700; margin: 0; color: var(--dark); }
        .drawer-close {
          background: none; border: none; font-size: 1.4rem; cursor: pointer;
          color: var(--text-muted); padding: 4px 8px; border-radius: 6px; transition: all 0.2s;
        }
        .drawer-close:hover { background: #f3f4f6; color: #111; }
        .drawer-body { padding: 22px 24px; overflow-y: auto; flex: 1; }
        .drawer-footer {
          padding: 14px 24px; border-top: 1px solid #f0e8ff;
          display: flex; gap: 10px; justify-content: flex-end;
          background: #fbf9ff; flex-shrink: 0;
        }

        /* Drag-and-drop upload zone */
        .drop-zone {
          border: 2px dashed #e2e8f0; border-radius: 12px; padding: 20px; text-align: center;
          cursor: pointer; transition: all 0.2s ease; background: #f8fafc;
          position: relative; margin-bottom: 14px;
        }
        .drop-zone:hover, .drop-zone.dragover { border-color: var(--purple); background: #f5f3ff; }
        .drop-zone-preview {
          max-width: 100%; max-height: 160px; border-radius: 8px;
          margin: 10px auto 0; display: none; object-fit: contain;
        }

        /* Multi-image boxes inside product drawers */
        .img-box {
          width: 72px; height: 72px; border: 1.5px solid #e2e8f0; border-radius: 8px;
          overflow: hidden; position: relative; cursor: pointer; background: #f8fafc;
          display: flex; align-items: center; justify-content: center; transition: border-color .2s;
        }
        .img-box:hover { border-color: var(--purple); }
        .img-box img { width: 100%; height: 100%; object-fit: cover; }
        .img-box .add-btn {
          width: 30px; height: 30px; border-radius: 50%; background: var(--purple);
          color: #fff; font-weight: 700; display: flex; align-items: center;
          justify-content: center; font-size: 1rem;
        }

        /* View Toggles & Grid Cards */
        .view-toggle-group {
          display: flex; align-items: center; background: #f1f5f9;
          padding: 4px; border-radius: 8px; gap: 4px;
        }
        .view-toggle-btn {
          background: transparent; border: none; color: #64748b; padding: 6px 12px;
          border-radius: 6px; font-size: 0.8rem; font-weight: 600; cursor: pointer;
          transition: all 0.2s; display: inline-flex; align-items: center; gap: 6px;
        }
        .view-toggle-btn.active {
          background: #ffffff; color: var(--purple); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        }
        .btn-icon-toggle {
          background: transparent; border: none; padding: 6px 10px; border-radius: 6px;
          cursor: pointer; color: #64748b; transition: all 0.2s; font-size: 0.85rem;
          display: inline-flex; align-items: center; justify-content: center;
        }
        .btn-icon-toggle.active {
          background: #fff; color: var(--purple); box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        }
        .view-container { display: none; }
        .view-container.active { display: block; }
        .products-grid-view {
          display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
          gap: 16px; padding: 20px;
        }
        .items-grid-view, .categories-grid-view {
          display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
          gap: 16px; padding: 20px;
        }
        .prod-card, .item-card, .category-card {
          background: #fff; border: 1px solid #f0e8ff; border-radius: 12px;
          overflow: hidden; transition: all 0.2s; display: flex; flex-direction: column;
        }
        .item-card, .category-card { padding: 14px; text-align: center; }
        .prod-card:hover, .item-card:hover, .category-card:hover {
          transform: translateY(-3px); box-shadow: 0 8px 20px rgba(74, 29, 107, 0.08);
          border-color: var(--purple);
        }
        .prod-card-img-wrap { position: relative; height: 155px; background: #f8fafc; overflow: hidden; }
        .prod-card-img { width: 100%; height: 100%; object-fit: cover; }
        .prod-card-body { padding: 14px; flex: 1; display: flex; flex-direction: column; gap: 6px; }
        .prod-card-title { font-weight: 700; font-size: 0.9rem; color: var(--dark); margin: 0; }
        .prod-card-meta { display: flex; justify-content: space-between; align-items: center; font-size: 0.85rem; }
        .prod-card-actions {
          display: flex; gap: 6px; margin-top: auto; padding-top: 10px;
          border-top: 1px dashed #f0e8ff; flex-wrap: wrap;
        }
        .item-card-img, .cat-card-img {
          width: 72px; height: 72px; object-fit: cover; border-radius: 12px;
          margin: 0 auto 10px; border: 1px solid #f0e8ff; display: block;
        }
        .item-card-placeholder, .cat-card-placeholder {
          width: 72px; height: 72px; border-radius: 12px; margin: 0 auto 10px;
          background: #f5f3ff; color: var(--purple); display: flex;
          align-items: center; justify-content: center; font-size: 1.8rem;
          border: 1px solid #e9d5ff;
        }
        .item-card-actions, .cat-card-actions {
          display: flex; gap: 6px; justify-content: center; margin-top: auto;
          padding-top: 10px; border-top: 1px dashed #f0e8ff; flex-wrap: wrap;
        }
        .prod-flag { font-size: 0.82rem; padding: 3px 6px; border-radius: 6px; background: #f8fafc; }
      `;
      document.head.appendChild(style);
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

  function renderPerPageHtml(perPage) {
    const val = Math.max(1, Math.min(100, Number(perPage) || 10));
    return `
      <form class="per-page-form" onsubmit="return false;">
        <label class="per-page-label">Show</label>
        <input type="number" name="per_page" min="1" max="100" value="${val}"
               class="per-page-input js-per-page-input" title="Items per page (1–100)">
      </form>
    `;
  }

  function bindPerPage(containerEl, onChange) {
    if (!containerEl) return;
    const input = containerEl.querySelector('.js-per-page-input');
    if (!input) return;
    let timer = null;
    const commit = () => {
      let val = parseInt(input.value, 10);
      if (isNaN(val) || val < 1) val = 10;
      if (val > 100) val = 100;
      input.value = val;
      onChange(val);
    };
    input.addEventListener('change', commit);
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        clearTimeout(timer);
        commit();
      }
    });
  }

  function renderPaginationHtml({ page, num_pages, total_count }) {
    const cur = Number(page) || 1;
    const totalPages = Number(num_pages) || 1;
    const count = Number(total_count) || 0;
    if (totalPages <= 1) {
      return count > 0
        ? `<div class="mgr-pagination-bar"><span class="mgr-pagination-info">Showing all ${count} items</span></div>`
        : '';
    }
    let pagesHtml = '';
    for (let i = 1; i <= totalPages; i++) {
      if (i === cur) {
        pagesHtml += `<span class="mgr-page-link active">${i}</span>`;
      } else if (i === 1 || i === totalPages || (i >= cur - 2 && i <= cur + 2)) {
        pagesHtml += `<button type="button" class="mgr-page-link" data-page="${i}">${i}</button>`;
      } else if (i === cur - 3 || i === cur + 3) {
        pagesHtml += `<span class="mgr-page-ellipsis">&hellip;</span>`;
      }
    }
    return `
      <div class="mgr-pagination-bar">
        <span class="mgr-pagination-info">Page ${cur} of ${totalPages} &middot; ${count} items</span>
        <nav class="mgr-pagination" aria-label="Pagination">
          ${cur > 1
            ? `<button type="button" class="mgr-page-link" data-page="${cur - 1}">&lsaquo; Prev</button>`
            : `<span class="mgr-page-link disabled">&lsaquo; Prev</span>`}
          ${pagesHtml}
          ${cur < totalPages
            ? `<button type="button" class="mgr-page-link" data-page="${cur + 1}">Next &rsaquo;</button>`
            : `<span class="mgr-page-link disabled">Next &rsaquo;</span>`}
        </nav>
      </div>
    `;
  }

  function bindPagination(containerEl, onPage) {
    if (!containerEl) return;
    containerEl.onclick = (e) => {
      const btn = e.target.closest('[data-page]');
      if (!btn) return;
      const p = parseInt(btn.dataset.page, 10);
      if (!isNaN(p)) onPage(p);
    };
  }

  function renderAlphaBarHtml({ selected_alpha, alpha_letters }) {
    const letters = alpha_letters || 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('');
    const sel = selected_alpha || '';
    const buttons = letters.map((ch) => `
      <button type="button" class="alpha-btn ${sel === ch ? 'active' : ''}" data-alpha="${ch}">${ch}</button>
    `).join('');
    return `
      <div class="alpha-filter-bar" role="navigation" aria-label="Alphabetical filter">
        <span class="alpha-filter-label">Filter by Name</span>
        <div class="alpha-filter-buttons">
          <button type="button" class="alpha-btn alpha-btn-all ${!sel ? 'active' : ''}" data-alpha="">All</button>
          <button type="button" class="alpha-btn ${sel === '0-9' ? 'active' : ''}" data-alpha="0-9">0&ndash;9</button>
          ${buttons}
        </div>
      </div>
    `;
  }

  function bindAlphaBar(containerEl, onAlpha) {
    if (!containerEl) return;
    containerEl.onclick = (e) => {
      const btn = e.target.closest('[data-alpha]');
      if (!btn) return;
      onAlpha(btn.dataset.alpha || '');
    };
  }

  function initDropZone(zoneEl, inputEl, previewImgEl) {
    if (!zoneEl || !inputEl) return;
    zoneEl.addEventListener('click', (e) => {
      if (e.target !== inputEl) inputEl.click();
    });
    zoneEl.addEventListener('dragover', (e) => {
      e.preventDefault();
      zoneEl.classList.add('dragover');
    });
    zoneEl.addEventListener('dragleave', () => zoneEl.classList.remove('dragover'));
    zoneEl.addEventListener('drop', (e) => {
      e.preventDefault();
      zoneEl.classList.remove('dragover');
      if (e.dataTransfer.files && e.dataTransfer.files.length) {
        inputEl.files = e.dataTransfer.files;
        showDropPreview(e.dataTransfer.files[0], previewImgEl);
      }
    });
    inputEl.addEventListener('change', () => {
      if (inputEl.files && inputEl.files[0]) {
        showDropPreview(inputEl.files[0], previewImgEl);
      }
    });
  }

  function showDropPreview(file, previewImgEl) {
    if (!previewImgEl || !file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      previewImgEl.src = ev.target.result;
      previewImgEl.style.display = 'block';
    };
    reader.readAsDataURL(file);
  }

  function bindBulkSelection(options) {
    const {
      rootEl = document,
      actionBarEl,
      countEl,
      clearBtnEl,
      selectAllSelector = '.bulk-select-all',
      itemSelector = '.bulk-item-checkbox',
    } = options;

    function sync() {
      const allCbs = Array.from(rootEl.querySelectorAll(itemSelector));
      const checked = allCbs.filter((cb) => cb.checked);
      const uniqueAll = new Set(allCbs.map((cb) => cb.value));
      const uniqueChecked = new Set(checked.map((cb) => cb.value));
      const count = uniqueChecked.size;

      allCbs.forEach((cb) => {
        const row = cb.closest('tr');
        if (row) row.classList.toggle('bulk-selected', cb.checked);
        const card = cb.closest('.bulk-card');
        if (card) card.classList.toggle('bulk-selected', cb.checked);
      });

      rootEl.querySelectorAll(selectAllSelector).forEach((sa) => {
        sa.checked = uniqueAll.size > 0 && count === uniqueAll.size;
        sa.indeterminate = count > 0 && count < uniqueAll.size;
      });

      if (actionBarEl) actionBarEl.classList.toggle('visible', count > 0);
      if (countEl) countEl.textContent = `${count} selected`;
    }

    function clearSelection() {
      rootEl.querySelectorAll(itemSelector).forEach((cb) => { cb.checked = false; });
      rootEl.querySelectorAll(selectAllSelector).forEach((sa) => {
        sa.checked = false;
        sa.indeterminate = false;
      });
      sync();
    }

    function getSelectedIds() {
      return Array.from(new Set(
        Array.from(rootEl.querySelectorAll(itemSelector))
          .filter((cb) => cb.checked)
          .map((cb) => cb.value)
      ));
    }

    rootEl.addEventListener('change', (e) => {
      if (e.target.matches(selectAllSelector)) {
        const checked = e.target.checked;
        rootEl.querySelectorAll(itemSelector).forEach((cb) => { cb.checked = checked; });
        sync();
      } else if (e.target.matches(itemSelector)) {
        // Keep matching checkboxes across table & grid views in sync
        const val = e.target.value;
        rootEl.querySelectorAll(`${itemSelector}[value="${CSS.escape(val)}"]`).forEach((cb) => {
          cb.checked = e.target.checked;
        });
        sync();
      }
    });

    if (clearBtnEl) {
      clearBtnEl.addEventListener('click', clearSelection);
    }

    return { sync, clearSelection, getSelectedIds };
  }

  function attachLiveSync({ fetchFn, onUpdate, initialData, bulkMgr = null, intervalMs = 2000 }) {
    if (!window.KavsAPI || typeof window.KavsAPI.startLiveSync !== 'function') return null;
    return window.KavsAPI.startLiveSync(fetchFn, onUpdate, {
      intervalMs,
      initialData,
      shouldSkip: () => {
        if (document.querySelector('.drawer-overlay.active, .drawer-overlay.open, .category-drawer.open, .drawer-panel.active')) {
          return true;
        }
        if (bulkMgr && typeof bulkMgr.getSelectedIds === 'function' && bulkMgr.getSelectedIds().length > 0) {
          return true;
        }
        const active = document.activeElement;
        if (active && ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName)) {
          return true;
        }
        return false;
      },
    });
  }

  window.MgrShell = {
    initManagerShell,
    renderPerPageHtml,
    bindPerPage,
    renderPaginationHtml,
    bindPagination,
    renderAlphaBarHtml,
    bindAlphaBar,
    initDropZone,
    bindBulkSelection,
    attachLiveSync,
    api: (path, options = {}) => window.KavsAPI.request(path, Object.assign({ scope: 'manager' }, options)),
    get: (path) => window.KavsAPI.get(path, 'manager'),
    post: (path, body) => window.KavsAPI.post(path, body, 'manager'),
  };
})(window);
