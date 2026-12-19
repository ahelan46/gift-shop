(function (window) {
  'use strict';

  function initHorizontalScrollers(root = document) {
    root.querySelectorAll('.kavs-scroll-wrap').forEach((wrap) => {
      const track = wrap.querySelector('.kavs-scroll-track, .options-grid');
      const prev = wrap.querySelector('.kavs-scroll-btn.prev');
      const next = wrap.querySelector('.kavs-scroll-btn.next');
      if (!track || !prev || !next) return;

      const updateButtons = () => {
        const overflow = track.scrollWidth > track.clientWidth + 4;
        prev.style.display = overflow && track.scrollLeft > 4 ? 'inline-flex' : overflow ? 'inline-flex' : 'none';
        next.style.display = overflow ? 'inline-flex' : 'none';
      };

      if (!wrap.dataset.scrollerBound) {
        wrap.dataset.scrollerBound = '1';
        prev.addEventListener('click', () => {
          track.scrollBy({ left: -Math.max(260, track.clientWidth * 0.7), behavior: 'smooth' });
        });
        next.addEventListener('click', () => {
          track.scrollBy({ left: Math.max(260, track.clientWidth * 0.7), behavior: 'smooth' });
        });
        track.addEventListener('scroll', updateButtons);
        window.addEventListener('resize', updateButtons);
      }
      setTimeout(updateButtons, 60);
    });
  }

  function renderHeader(bootstrap, activePage = '') {
    const host = document.getElementById('kavsHeader');
    if (!host) return;
    const { escapeHtml, queryParam } = window.KavsAPI;
    const user = (bootstrap && bootstrap.user) || { authenticated: false };
    const cartCount = (bootstrap && bootstrap.cart_count) || 0;
    const q = queryParam('q');

    const authSection = user.authenticated
      ? `<a href="profile.html" class="kavs-icon-link"><i class="fa fa-user"></i> ${escapeHtml(user.username)} (${user.reward_points || 0} pts)</a>
         <a href="orders.html" class="kavs-icon-link"><i class="fa fa-box"></i> Orders</a>
         <button type="button" id="kavsLogoutBtn" class="kavs-icon-link"><i class="fa fa-right-from-bracket"></i> Logout</button>`
      : `<a href="login.html" class="kavs-icon-link"><i class="fa fa-user"></i> Sign In</a>`;

    host.innerHTML = `
      <header class="kavs-site-header">
        <div class="kavs-header-top">
          <a href="index.html" class="kavs-brand-logo">KAVS GIFT STUDIO</a>
          <form class="kavs-search-form" id="kavsGlobalSearchForm">
            <input type="text" id="kavsGlobalSearchInput" value="${escapeHtml(q)}" placeholder="Search hampers, bouquets, personalized gifts...">
            <button type="submit" aria-label="Search"><i class="fa fa-magnifying-glass"></i></button>
          </form>
          <div class="kavs-header-actions">
            ${authSection}
            <a href="wishlist.html" class="kavs-icon-link"><i class="fa fa-heart"></i> Wishlist</a>
            <a href="notifications.html" class="kavs-icon-link"><i class="fa fa-bell"></i></a>
            <a href="cart.html" class="kavs-icon-link kavs-cart-pill"><i class="fa fa-bag-shopping"></i> Cart (<span id="navCartBadge">${cartCount}</span>)</a>
          </div>
        </div>
        <nav class="kavs-nav-bar">
          <a href="index.html" class="${activePage === 'home' ? 'active' : ''}">Home</a>
          <a href="shop.html" class="${activePage === 'shop' ? 'active' : ''}">Shop All</a>
          <a href="categories.html" class="${activePage === 'categories' ? 'active' : ''}">Categories</a>
          <a href="build-box.html" class="${activePage === 'build-box' ? 'active' : ''}"><i class="fa fa-box-open"></i> Build Your Own Box</a>
          <a href="ai-finder.html" class="${activePage === 'ai-finder' ? 'active' : ''}"><i class="fa fa-wand-magic-sparkles"></i> Gift Finder</a>
          <a href="reminders.html" class="${activePage === 'reminders' ? 'active' : ''}">Reminders</a>
          <a href="contact.html" class="${activePage === 'contact' ? 'active' : ''}">About / Contact</a>
          <a href="manager/index.html" style="color:var(--kavs-gold-dark);"><i class="fa fa-gauge-high"></i> Manager</a>
        </nav>
      </header>
    `;

    const form = document.getElementById('kavsGlobalSearchForm');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        const term = (document.getElementById('kavsGlobalSearchInput').value || '').trim();
        window.location.href = term ? `shop.html?q=${encodeURIComponent(term)}` : 'shop.html';
      });
    }

    const logoutBtn = document.getElementById('kavsLogoutBtn');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', async () => {
        try {
          await window.KavsAPI.post('/api/auth/logout/', {});
        } catch (_) {}
        window.KavsAPI.setToken('customer', '');
        window.location.href = 'index.html';
      });
    }
  }

  function renderFooter(footer) {
    const host = document.getElementById('kavsFooter');
    if (!host || !footer) return;
    const { escapeHtml, mapStoreUrl } = window.KavsAPI;

    const col1Html = (footer.col1_links || [])
      .map((l) => `<li><a href="${escapeHtml(mapStoreUrl(l.url))}">${escapeHtml(l.label)}</a></li>`)
      .join('');
    const col2Html = (footer.col2_links || [])
      .map((l) => `<li><a href="${escapeHtml(mapStoreUrl(l.url))}">${escapeHtml(l.label)}</a></li>`)
      .join('');

    const socialIcons = {
      instagram: 'fa-brands fa-instagram',
      whatsapp: 'fa-brands fa-whatsapp',
      mail: 'fa-solid fa-envelope',
      facebook: 'fa-brands fa-facebook',
      threads: 'fa-brands fa-threads',
    };

    const socialHtml = (footer.social_links || [])
      .map((s) => `
        <li>
          <a href="${escapeHtml(s.url)}" target="_blank" rel="noopener" style="display:inline-flex;align-items:center;gap:8px;">
            <i class="${socialIcons[s.key] || 'fa fa-link'}"></i>
            <span><strong>${escapeHtml(s.name)}:</strong> ${escapeHtml(s.label)}</span>
          </a>
        </li>
      `)
      .join('');

    host.innerHTML = `
      <footer class="kavs-footer">
        <div class="kavs-footer-grid">
          <div>
            <h4>${escapeHtml(footer.brand_name)}</h4>
            <p style="font-weight:600;color:#fff;margin-bottom:8px;">${escapeHtml(footer.brand_tagline)}</p>
            <p style="font-size:0.86rem;line-height:1.55;color:#C8BFAE;">${escapeHtml(footer.brand_description)}</p>
          </div>
          <div>
            <h4>${escapeHtml(footer.col1_title || 'Shop & Collections')}</h4>
            <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:8px;">${col1Html}</ul>
          </div>
          <div>
            <h4>${escapeHtml(footer.col2_title || 'Customer Care')}</h4>
            <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:8px;">${col2Html}</ul>
          </div>
          <div>
            <h4>${escapeHtml(footer.contact_title || 'Visit & Contact Us')}</h4>
            <div style="font-size:0.86rem;display:flex;flex-direction:column;gap:6px;color:#D2C9BA;">
              <div>${escapeHtml(footer.address_line_1)}</div>
              <div>${escapeHtml(footer.address_line_2)}</div>
              <div><i class="fa fa-phone"></i> ${escapeHtml(footer.phone_number)}</div>
              <div><i class="fa fa-envelope"></i> ${escapeHtml(footer.contact_email)}</div>
              <div><i class="fa fa-clock"></i> ${escapeHtml(footer.opening_hours)}</div>
              ${footer.extra_note ? `<div style="color:var(--kavs-gold);margin-top:4px;">${escapeHtml(footer.extra_note)}</div>` : ''}
            </div>
          </div>
          <div>
            <h4>${escapeHtml(footer.social_title || 'Connect With Us')}</h4>
            <ul style="list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:9px;">${socialHtml}</ul>
          </div>
        </div>
        <div class="kavs-footer-bottom">
          <div>${escapeHtml(footer.copyright_text)}</div>
          <div>${escapeHtml(footer.bottom_tagline)}</div>
          <div style="display:flex;gap:14px;">
            ${footer.bottom_link1_label ? `<a href="${escapeHtml(mapStoreUrl(footer.bottom_link1_url))}">${escapeHtml(footer.bottom_link1_label)}</a>` : ''}
            ${footer.bottom_link2_label ? `<a href="${escapeHtml(mapStoreUrl(footer.bottom_link2_url))}">${escapeHtml(footer.bottom_link2_label)}</a>` : ''}
          </div>
        </div>
      </footer>
    `;
  }

  function renderProductCard(p) {
    const { escapeHtml, mediaUrl } = window.KavsAPI;
    const img = p.image_1
      ? `<img src="${escapeHtml(mediaUrl(p.image_1))}" alt="${escapeHtml(p.name)}">`
      : `<div style="font-size:2.6rem;">🎁</div>`;
    const discountBadge = p.discount_percent > 0
      ? `<span class="kavs-discount-badge">${p.discount_percent}% off</span>`
      : '';
    const priceHtml = p.discount_price !== null
      ? `<strong style="font-size:1.05rem;">₹${Number(p.discount_price).toFixed(2)}</strong> <del style="color:var(--kavs-muted);font-size:0.84rem;">₹${Number(p.price).toFixed(2)}</del>`
      : `<strong style="font-size:1.05rem;">₹${Number(p.price).toFixed(2)}</strong>`;

    return `
      <div class="kavs-prod-card">
        <a href="product.html?slug=${encodeURIComponent(p.slug)}" class="kavs-prod-img-wrap">
          ${discountBadge}
          ${img}
        </a>
        <div class="kavs-prod-body">
          <div class="kavs-prod-cat">${escapeHtml(p.category_name)}</div>
          <a href="product.html?slug=${encodeURIComponent(p.slug)}" class="kavs-prod-title">${escapeHtml(p.name)}</a>
          <div>${priceHtml}</div>
          <div style="margin-top:auto;display:flex;gap:8px;padding-top:6px;">
            <a href="product.html?slug=${encodeURIComponent(p.slug)}" class="btn-primary" style="flex:1;text-align:center;padding:8px 10px;border-radius:8px;text-decoration:none;font-size:0.82rem;">View</a>
            <button type="button" class="btn-secondary js-quick-cart" data-product-id="${p.id}" style="padding:8px 12px;border-radius:8px;font-size:0.82rem;cursor:pointer;" ${p.is_in_stock ? '' : 'disabled'}>
              <i class="fa fa-cart-plus"></i>
            </button>
          </div>
        </div>
      </div>
    `;
  }

  async function initStorefrontShell(activePage = '') {
    try {
      const bootstrap = await window.KavsAPI.get('/api/bootstrap/');
      window.KAVS_BOOTSTRAP = bootstrap;
      renderHeader(bootstrap, activePage);
      renderFooter(bootstrap.footer);
      document.addEventListener('click', async (e) => {
        const btn = e.target.closest('.js-quick-cart');
        if (!btn) return;
        const pid = btn.dataset.productId;
        btn.disabled = true;
        try {
          const res = await window.KavsAPI.post(`/api/cart/add/${pid}/`, { quantity: 1 });
          const badge = document.getElementById('navCartBadge');
          if (badge) badge.textContent = res.cart_count;
          window.KavsAPI.showToast('Added product to cart!', 'success');
        } catch (err) {
          window.KavsAPI.showToast(err.message, 'error');
        } finally {
          btn.disabled = false;
        }
      });
      return bootstrap;
    } catch (err) {
      const host = document.getElementById('kavsHeader');
      if (host) {
        host.innerHTML = `<div style="background:#991b1b;color:#fff;padding:12px 20px;text-align:center;font-size:0.9rem;">Backend API unreachable at <code>${window.KavsAPI.API_BASE}</code>. Start the Django backend server first.</div>`;
      }
      throw err;
    }
  }

  window.KavsShell = {
    initStorefrontShell,
    initHorizontalScrollers,
    renderProductCard,
    updateCartBadge(count) {
      const badge = document.getElementById('navCartBadge');
      if (badge) badge.textContent = count;
    },
  };
})(window);
