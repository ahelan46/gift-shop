(function (window) {
  'use strict';

  function ensureStorefrontHead() {
    if (!document.querySelector('link[href*="font-awesome"]')) {
      const fa = document.createElement('link');
      fa.rel = 'stylesheet';
      fa.href = 'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.2/css/all.min.css';
      document.head.appendChild(fa);
    }
    if (!document.querySelector('link[href*="Playfair+Display"]')) {
      const gf = document.createElement('link');
      gf.rel = 'stylesheet';
      gf.href = 'https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Playfair+Display:ital,wght@0,500;0,600;0,700;1,400&family=Quicksand:wght@500;600;700&display=swap';
      document.head.appendChild(gf);
    }
    document.body.style.fontFamily = "'Outfit', sans-serif";
  }

  function initHorizontalScrollers(root = document) {
    root.querySelectorAll('.kavs-scroll-wrap').forEach((wrap) => {
      const track = wrap.querySelector('.kavs-scroll-track, .options-grid');
      const prevBtn = wrap.querySelector('.kavs-scroll-btn.prev');
      const nextBtn = wrap.querySelector('.kavs-scroll-btn.next');
      if (!track) return;

      function updateState() {
        const maxScroll = Math.max(0, track.scrollWidth - track.clientWidth);
        if (prevBtn) prevBtn.classList.toggle('is-edge', track.scrollLeft <= 4);
        if (nextBtn) nextBtn.classList.toggle('is-edge', track.scrollLeft >= maxScroll - 4);
      }

      if (wrap.dataset.scrollerBound !== 'true') {
        wrap.dataset.scrollerBound = 'true';
        if (prevBtn) {
          prevBtn.addEventListener('click', (e) => {
            e.preventDefault();
            const step = Math.max(240, Math.round(track.clientWidth * 0.75));
            track.scrollBy({ left: -step, behavior: 'smooth' });
          });
        }
        if (nextBtn) {
          nextBtn.addEventListener('click', (e) => {
            e.preventDefault();
            const step = Math.max(240, Math.round(track.clientWidth * 0.75));
            track.scrollBy({ left: step, behavior: 'smooth' });
          });
        }
        track.addEventListener('scroll', updateState, { passive: true });
        window.addEventListener('resize', updateState);
      }
      wrap._refreshScrollState = updateState;
      setTimeout(updateState, 60);
    });
  }

  window.initHorizontalScrollers = initHorizontalScrollers;
  window.refreshScrollButtons = function () {
    document.querySelectorAll('.kavs-scroll-wrap').forEach((wrap) => {
      if (typeof wrap._refreshScrollState === 'function') {
        wrap._refreshScrollState();
      }
    });
  };

  function socialIconHtml(key) {
    if (key === 'instagram') return '<i class="fa-brands fa-instagram"></i>';
    if (key === 'whatsapp') return '<i class="fa-brands fa-whatsapp"></i>';
    if (key === 'mail') return '<i class="fa-regular fa-envelope"></i>';
    if (key === 'facebook') return '<i class="fa-brands fa-facebook-f"></i>';
    if (key === 'threads') return '<i class="fa-brands fa-threads"></i>';
    return '<i class="fa-solid fa-link"></i>';
  }

  function renderHeader(bootstrap, activePage = '') {
    const host = document.getElementById('kavsHeader');
    if (!host) return;
    const { escapeHtml, queryParam } = window.KavsAPI;
    const user = (bootstrap && bootstrap.user) || { authenticated: false };
    const cartCount = (bootstrap && bootstrap.cart_count) || 0;
    const q = queryParam('q');
    const cat = queryParam('category');
    const bestseller = queryParam('bestseller');

    const accountHtml = user.authenticated
      ? `
        <a href="profile.html" class="kavs-icon-link" title="My Dashboard">
          <i class="fa-regular fa-user"></i>
          <span class="kavs-icon-text">${escapeHtml((user.username || '').slice(0, 12))}</span>
        </a>
        <div class="kavs-account-dropdown">
          <div class="kavs-dropdown-head">
            <span class="kavs-dropdown-greeting">Welcome back,</span>
            <strong>${escapeHtml(user.username)}</strong>
          </div>
          <a href="profile.html"><i class="fa-regular fa-id-badge"></i> My Dashboard</a>
          <a href="orders.html"><i class="fa-solid fa-box"></i> My Orders</a>
          <a href="reminders.html"><i class="fa-regular fa-calendar"></i> Date Reminders</a>
          <a href="notifications.html"><i class="fa-regular fa-bell"></i> Notifications</a>
          <div class="kavs-dropdown-divider"></div>
          <a href="#logout" class="kavs-dropdown-logout js-kavs-logout"><i class="fa-solid fa-arrow-right-from-bracket"></i> Sign Out</a>
        </div>
      `
      : `
        <a href="login.html" class="kavs-icon-link" title="Sign In">
          <i class="fa-regular fa-user"></i>
          <span class="kavs-icon-text">Sign In</span>
        </a>
      `;

    host.innerHTML = `
      <header id="kavs-header">
        <div class="kavs-header-top">
          <div class="kavs-header-left">
            <button type="button" id="amz-sidebar-open" class="kavs-menu-btn" aria-label="Open customer menu">
              <i class="fa-solid fa-bars"></i>
              <span>Menu</span>
            </button>
          </div>

          <div class="kavs-header-center">
            <a href="index.html" class="kavs-brand-logo">KAVS GIFT STUDIO</a>
          </div>

          <div class="kavs-header-right">
            <form action="shop.html" method="GET" class="kavs-search-form" id="kavsGlobalSearchForm" role="search">
              <input type="text" name="q" id="kavsGlobalSearchInput" class="kavs-search-input" placeholder="Search..." value="${escapeHtml(q)}" aria-label="Search gifts">
              <button type="submit" class="kavs-search-btn" aria-label="Submit search">
                <i class="fa-solid fa-magnifying-glass"></i>
              </button>
            </form>

            <div class="kavs-utility-actions">
              <div class="kavs-account-wrap">${accountHtml}</div>
              <a href="wishlist.html" class="kavs-icon-link" title="Wishlist">
                <i class="fa-regular fa-heart"></i>
              </a>
              <a href="cart.html" class="kavs-icon-link kavs-cart-link" title="Shopping Bag">
                <i class="fa-solid fa-bag-shopping"></i>
                <span class="kavs-cart-badge" id="navCartBadge">${cartCount}</span>
              </a>
            </div>
          </div>
        </div>

        <nav class="kavs-header-nav" aria-label="Primary Navigation">
          <a href="index.html" class="kavs-nav-link ${activePage === 'home' ? 'active' : ''}">HOME</a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="shop.html" class="kavs-nav-link ${activePage === 'shop' && !q && !cat && !bestseller ? 'active' : ''}">SHOP ALL</a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="shop.html?q=hamper" class="kavs-nav-link ${q === 'hamper' ? 'active' : ''}">HAMPERS</a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="shop.html?category=bouquets" class="kavs-nav-link ${cat === 'bouquets' ? 'active' : ''}">BOUQUETS</a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="shop.html?bestseller=true" class="kavs-nav-link ${bestseller === 'true' ? 'active' : ''}">BESTSELLERS</a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="build-box.html" class="kavs-nav-link kavs-nav-highlight ${activePage === 'build-box' ? 'active' : ''}">
            <i class="fa-solid fa-box-open"></i> BUILD YOUR OWN BOX
          </a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="ai-finder.html" class="kavs-nav-link kavs-nav-highlight ${activePage === 'ai-finder' ? 'active' : ''}">
            <i class="fa-solid fa-wand-magic-sparkles"></i> GIFT FINDER
          </a>
          <span class="kavs-nav-divider" aria-hidden="true"></span>
          <a href="contact.html" class="kavs-nav-link ${activePage === 'contact' ? 'active' : ''}">ABOUT US</a>
        </nav>
      </header>
    `;

    // Drawer + Overlay + Smart Scrolling Header
    let overlay = document.getElementById('amz-sidebar-overlay');
    let sidebar = document.getElementById('amz-sidebar');
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.id = 'amz-sidebar-overlay';
      overlay.className = 'amz-sidebar-overlay';
      document.body.appendChild(overlay);
    }
    if (!sidebar) {
      sidebar = document.createElement('div');
      sidebar.id = 'amz-sidebar';
      sidebar.className = 'amz-sidebar';
      document.body.appendChild(sidebar);
    }
    sidebar.innerHTML = `
      <div class="amz-sidebar-header">
        ${user.authenticated ? `<i class="fa fa-user-circle"></i> Hello, ${escapeHtml(user.username)}` : `<i class="fa fa-user-circle"></i> Hello, sign in`}
        <button id="amz-sidebar-close" class="amz-sidebar-close" aria-label="Close menu"><i class="fa fa-times"></i></button>
      </div>
      <div class="amz-sidebar-content">
        <div class="amz-sidebar-section">
          <div class="amz-sidebar-title">Shop Collections</div>
          <a href="index.html" class="amz-sidebar-item"><i class="fa fa-home"></i>Home</a>
          <a href="shop.html" class="amz-sidebar-item"><i class="fa fa-gift"></i>Shop All</a>
          <a href="shop.html?q=hamper" class="amz-sidebar-item"><i class="fa fa-basket-shopping"></i>Hampers</a>
          <a href="shop.html?category=bouquets" class="amz-sidebar-item"><i class="fa fa-spa"></i>Bouquets</a>
          <a href="shop.html?bestseller=true" class="amz-sidebar-item"><i class="fa fa-award"></i>Bestsellers</a>
          <a href="build-box.html" class="amz-sidebar-item"><i class="fa fa-box-open"></i>Build Your Own Box</a>
          <a href="ai-finder.html" class="amz-sidebar-item"><i class="fa fa-wand-magic-sparkles"></i>Gift Finder</a>
        </div>
        <div class="amz-sidebar-divider"></div>
        <div class="amz-sidebar-section">
          <div class="amz-sidebar-title">My Account</div>
          <a href="profile.html" class="amz-sidebar-item"><i class="fa fa-user"></i>Dashboard &amp; Profile</a>
          <a href="orders.html" class="amz-sidebar-item"><i class="fa fa-box"></i>My Orders</a>
          <a href="wishlist.html" class="amz-sidebar-item"><i class="fa fa-heart"></i>Wishlist</a>
          <a href="cart.html" class="amz-sidebar-item"><i class="fa fa-shopping-bag"></i>My Cart</a>
          <a href="reminders.html" class="amz-sidebar-item"><i class="fa fa-calendar-days"></i>Date Reminders</a>
          <a href="notifications.html" class="amz-sidebar-item"><i class="fa fa-bell"></i>Notifications</a>
        </div>
        <div class="amz-sidebar-divider"></div>
        <div class="amz-sidebar-section">
          <div class="amz-sidebar-title">Studio &amp; Support</div>
          <a href="contact.html" class="amz-sidebar-item"><i class="fa fa-circle-info"></i>About Us &amp; Contact</a>
          <a href="faq.html" class="amz-sidebar-item"><i class="fa fa-circle-question"></i>FAQs</a>
          ${user.authenticated
            ? `<a href="#logout" class="amz-sidebar-item js-kavs-logout"><i class="fa fa-sign-out-alt"></i>Sign Out</a>`
            : `<a href="login.html" class="amz-sidebar-item"><i class="fa fa-sign-in-alt"></i>Sign In</a>`}
        </div>
      </div>
    `;

    const openBtn = document.getElementById('amz-sidebar-open');
    const closeBtn = document.getElementById('amz-sidebar-close');
    const closeSidebar = () => {
      sidebar.classList.remove('active');
      overlay.classList.remove('active');
      document.body.style.overflow = '';
    };
    if (openBtn) {
      openBtn.addEventListener('click', (e) => {
        e.preventDefault();
        sidebar.classList.add('active');
        overlay.classList.add('active');
        document.body.style.overflow = 'hidden';
      });
    }
    if (closeBtn) closeBtn.addEventListener('click', closeSidebar);
    if (!overlay.dataset.closeBound) {
      overlay.dataset.closeBound = '1';
      overlay.addEventListener('click', closeSidebar);
    }

    const headerEl = document.getElementById('kavs-header');
    if (headerEl && !window._kavsScrollBound) {
      window._kavsScrollBound = true;
      let lastScrollY = window.scrollY;
      let ticking = false;
      window.addEventListener('scroll', () => {
        if (!ticking) {
          window.requestAnimationFrame(() => {
            const h = document.getElementById('kavs-header');
            const currentScrollY = window.scrollY;
            if (h) {
              if (currentScrollY > lastScrollY && currentScrollY > 120) {
                h.classList.add('header-hidden');
              } else if (currentScrollY < lastScrollY) {
                h.classList.remove('header-hidden');
              }
            }
            lastScrollY = currentScrollY;
            ticking = false;
          });
          ticking = true;
        }
      });
    }

    const form = document.getElementById('kavsGlobalSearchForm');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        const term = (document.getElementById('kavsGlobalSearchInput').value || '').trim();
        const targetUrl = term ? `shop.html?q=${encodeURIComponent(term)}` : 'shop.html';
        if (window.KavsShell && typeof window.KavsShell.navigateTo === 'function') {
          window.KavsShell.navigateTo(targetUrl);
        } else {
          window.location.href = targetUrl;
        }
      });
    }

    document.querySelectorAll('.js-kavs-logout').forEach((btn) => {
      btn.addEventListener('click', async (e) => {
        e.preventDefault();
        try { await window.KavsAPI.post('/api/auth/logout/', {}); } catch (_) {}
        window.KavsAPI.setToken('customer', '');
        try { sessionStorage.removeItem('kavs_bootstrap_cache'); } catch (_) {}
        if (window.KavsShell && typeof window.KavsShell.navigateTo === 'function') {
          window.KavsShell.navigateTo('index.html');
        } else {
          window.location.href = 'index.html';
        }
      });
    });
  }

  function renderFooter(footer) {
    const host = document.getElementById('kavsFooter');
    if (!host || !footer) return;
    const { escapeHtml, mapStoreUrl } = window.KavsAPI;

    const col1Html = (footer.col1_links && footer.col1_links.length)
      ? footer.col1_links.map((l) => `<li><a href="${escapeHtml(mapStoreUrl(l.url))}">${escapeHtml(l.label)}</a></li>`).join('')
      : `<li><a href="shop.html">Shop All Gifts</a></li><li><a href="categories.html">Categories</a></li><li><a href="ai-finder.html">Gift Finder</a></li>`;

    const col2Html = (footer.col2_links && footer.col2_links.length)
      ? footer.col2_links.map((l) => `<li><a href="${escapeHtml(mapStoreUrl(l.url))}">${escapeHtml(l.label)}</a></li>`).join('')
      : `<li><a href="profile.html">My Account</a></li><li><a href="orders.html">My Orders</a></li><li><a href="faq.html">FAQs</a></li><li><a href="contact.html">Contact Us</a></li>`;

    const socialLinks = footer.social_links || [];
    const socialPillsHtml = socialLinks.length ? `
      <div class="kavs-footer-social-pills" aria-label="Social Media Links">
        ${socialLinks.map((s) => `
          <a href="${escapeHtml(s.url)}" class="kavs-footer-social-pill"
             ${s.key !== 'mail' ? 'target="_blank" rel="noopener noreferrer"' : ''}
             title="${escapeHtml(s.name)}: ${escapeHtml(s.label)}" aria-label="${escapeHtml(s.name)}">
            ${socialIconHtml(s.key)}
          </a>
        `).join('')}
      </div>
    ` : '';

    const socialListHtml = socialLinks.map((s) => `
      <li>
        <a href="${escapeHtml(s.url)}" class="kavs-footer-social-link"
           ${s.key !== 'mail' ? 'target="_blank" rel="noopener noreferrer"' : ''}>
          <span class="kavs-footer-social-icon">${socialIconHtml(s.key)}</span>
          <span class="kavs-footer-social-meta">
            <span class="kavs-footer-social-name">${escapeHtml(s.name)}</span>
            <span>${escapeHtml(s.label)}</span>
          </span>
        </a>
      </li>
    `).join('');

    const phoneHref = (footer.phone_number || '').replace(/\s+/g, '');

    host.innerHTML = `
      <footer class="kavs-footer">
        <div class="kavs-footer-inner">
          <div class="kavs-footer-grid">
            <div class="kavs-footer-brand-col">
              <div class="kavs-footer-brand">${escapeHtml(footer.brand_name || 'KAVS GIFT STUDIO')}</div>
              ${footer.brand_tagline ? `<div class="kavs-footer-tagline">${escapeHtml(footer.brand_tagline)}</div>` : ''}
              ${footer.brand_description ? `<p class="kavs-footer-desc">${escapeHtml(footer.brand_description)}</p>` : ''}
              ${socialPillsHtml}
            </div>

            <div>
              <h4 class="kavs-footer-heading">${escapeHtml(footer.col1_title || 'Shop & Collections')}</h4>
              <ul class="kavs-footer-list">${col1Html}</ul>
            </div>

            <div>
              <h4 class="kavs-footer-heading">${escapeHtml(footer.col2_title || 'Customer Care')}</h4>
              <ul class="kavs-footer-list">${col2Html}</ul>
            </div>

            <div>
              <h4 class="kavs-footer-heading">${escapeHtml(footer.contact_title || 'Visit & Contact Us')}</h4>
              <ul class="kavs-footer-contact-list">
                ${(footer.address_line_1 || footer.address_line_2) ? `
                  <li class="kavs-footer-contact-item">
                    <i class="fa-solid fa-location-dot"></i>
                    <span>
                      ${footer.address_line_1 ? escapeHtml(footer.address_line_1) : ''}
                      ${footer.address_line_1 && footer.address_line_2 ? '<br>' : ''}
                      ${footer.address_line_2 ? escapeHtml(footer.address_line_2) : ''}
                    </span>
                  </li>
                ` : ''}
                ${footer.phone_number ? `
                  <li class="kavs-footer-contact-item">
                    <i class="fa-solid fa-phone"></i>
                    <a href="tel:${escapeHtml(phoneHref)}">${escapeHtml(footer.phone_number)}</a>
                  </li>
                ` : ''}
                ${footer.contact_email ? `
                  <li class="kavs-footer-contact-item">
                    <i class="fa-regular fa-envelope"></i>
                    <a href="mailto:${escapeHtml(footer.contact_email)}">${escapeHtml(footer.contact_email)}</a>
                  </li>
                ` : ''}
                ${footer.opening_hours ? `
                  <li class="kavs-footer-contact-item">
                    <i class="fa-regular fa-clock"></i>
                    <span>${escapeHtml(footer.opening_hours)}</span>
                  </li>
                ` : ''}
                ${footer.extra_note ? `
                  <li class="kavs-footer-contact-item">
                    <i class="fa-solid fa-gift"></i>
                    <span>${escapeHtml(footer.extra_note)}</span>
                  </li>
                ` : ''}
              </ul>
            </div>

            <div>
              <h4 class="kavs-footer-heading">${escapeHtml(footer.social_title || 'Connect With Us')}</h4>
              <ul class="kavs-footer-social-list">${socialListHtml}</ul>
            </div>
          </div>

          <div class="kavs-footer-bottom">
            <div class="kavs-footer-bottom-left">
              <span>${escapeHtml(footer.copyright_text || '© 2026 Kavs Gift Studio. All rights reserved.')}</span>
              ${footer.bottom_tagline ? `<span class="kavs-footer-bottom-sep">|</span><span>${escapeHtml(footer.bottom_tagline)}</span>` : ''}
            </div>
            <div class="kavs-footer-bottom-links">
              ${footer.bottom_link1_label ? `<a href="${escapeHtml(mapStoreUrl(footer.bottom_link1_url || '/faq/'))}">${escapeHtml(footer.bottom_link1_label)}</a>` : ''}
              ${footer.bottom_link2_label ? `<a href="${escapeHtml(mapStoreUrl(footer.bottom_link2_url || '/contact/'))}">${escapeHtml(footer.bottom_link2_label)}</a>` : ''}
            </div>
          </div>
        </div>
      </footer>
    `;

    // WhatsApp Floating Button
    if (!document.querySelector('.whatsapp-float')) {
      const wa = document.createElement('a');
      wa.href = footer.whatsapp_url || 'https://wa.me/919876543210?text=Hi%20Kavs%20Gift%20Studio,%20I%27d%20like%20to%20inquire%20about%20a%20customized%20gift!';
      wa.className = 'whatsapp-float';
      wa.target = '_blank';
      wa.rel = 'noopener noreferrer';
      wa.title = 'Chat on WhatsApp';
      wa.innerHTML = '<i class="fab fa-whatsapp"></i>';
      document.body.appendChild(wa);
    }
  }

  function renderProductCard(p) {
    const { escapeHtml, mediaUrl } = window.KavsAPI;
    const isAuth = Boolean(window.KAVS_BOOTSTRAP && window.KAVS_BOOTSTRAP.user && window.KAVS_BOOTSTRAP.user.authenticated);
    const inWish = Boolean(p.in_wishlist);
    const cardUrl = p.image_1 ? mediaUrl(p.image_1, { w: 400, h: 400, fo: 'auto', f: 'webp' }) : '';
    const imgHtml = cardUrl
      ? `<img src="${escapeHtml(cardUrl)}" loading="lazy" alt="${escapeHtml(p.name)}" style="width:100%;height:100%;object-fit:cover;transition:transform 0.5s ease;" onmouseover="this.style.transform='scale(1.05)'" onmouseout="this.style.transform='scale(1)'">`
      : `<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;background-color:#F5F5F5;"><i class="fa fa-image" style="font-size:3rem;color:#CCC;"></i></div>`;

    const wishBtn = isAuth
      ? `<button type="button" class="wishlist-btn-toggle js-card-wish ${inWish ? 'active' : ''}" data-product-id="${p.id}" title="Add to Wishlist"
            style="position:absolute;top:10px;right:10px;background:rgba(255,255,255,0.8);border:none;border-radius:50%;width:35px;height:35px;display:flex;align-items:center;justify-content:center;cursor:pointer;z-index:5;color:${inWish ? 'var(--accent-gold)' : '#888'};transition:all 0.3s ease;">
           <i class="fa-${inWish ? 'solid' : 'regular'} fa-heart"></i>
         </button>`
      : `<a href="login.html" class="wishlist-btn-toggle" title="Login to save to Wishlist"
            style="position:absolute;top:10px;right:10px;background:rgba(255,255,255,0.8);border:none;border-radius:50%;width:35px;height:35px;display:flex;align-items:center;justify-content:center;cursor:pointer;z-index:5;color:#888;transition:all 0.3s ease;">
           <i class="fa-regular fa-heart"></i>
         </a>`;

    const priceHtml = p.discount_price !== null && p.discount_price !== undefined
      ? `<span style="font-size:1.1rem;">₹${Number(p.discount_price).toFixed(2)}</span>
         <span style="font-size:0.9rem;text-decoration:line-through;color:var(--text-muted);margin-left:5px;">₹${Number(p.price).toFixed(2)}</span>`
      : `<span style="font-size:1.1rem;">₹${Number(p.price).toFixed(2)}</span>`;

    return `
      <div class="product-card" style="display:flex;flex-direction:column;align-items:center;text-align:center;gap:10px;transition:transform 0.3s ease;">
        <div class="product-image-container" style="border-radius:8px;overflow:hidden;position:relative;width:100%;aspect-ratio:1/1;box-shadow:0 4px 15px rgba(0,0,0,0.05);background:#FFF;">
          ${wishBtn}
          <a href="product.html?slug=${encodeURIComponent(p.slug)}" style="display:block;width:100%;height:100%;">
            ${imgHtml}
          </a>
        </div>
        <div style="padding-top:5px;">
          <a href="product.html?slug=${encodeURIComponent(p.slug)}" style="text-decoration:none;">
            <h3 style="font-family:'Quicksand',sans-serif;font-size:1.05rem;font-weight:600;color:var(--text-primary);margin-bottom:5px;">${escapeHtml(p.name)}</h3>
          </a>
          <div style="font-family:'Outfit',sans-serif;font-weight:700;color:var(--text-primary);">
            ${priceHtml}
          </div>
        </div>
      </div>
    `;
  }

  const BOOTSTRAP_CACHE_KEY = 'kavs_bootstrap_cache';
  const REDUCED_MOTION = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let _isNavigating = false;
  let _progressEl = null;

  function ensureProgressBar() {
    if (_progressEl && document.body.contains(_progressEl)) return _progressEl;
    _progressEl = document.createElement('div');
    _progressEl.id = 'kavsNavProgress';
    _progressEl.className = 'kavs-nav-progress';
    _progressEl.setAttribute('aria-hidden', 'true');
    _progressEl.innerHTML = '<div class="kavs-nav-progress-bar"></div>';
    document.body.appendChild(_progressEl);
    return _progressEl;
  }

  function startProgressBar() {
    const bar = ensureProgressBar();
    bar.classList.remove('is-done');
    void bar.offsetWidth;
    bar.classList.add('is-active', 'is-loading');
  }

  function finishProgressBar() {
    const bar = ensureProgressBar();
    bar.classList.remove('is-loading');
    bar.classList.add('is-done');
    window.setTimeout(() => {
      bar.classList.remove('is-active', 'is-done');
    }, 240);
  }

  function readCachedBootstrap() {
    try {
      const raw = sessionStorage.getItem(BOOTSTRAP_CACHE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === 'object' ? parsed : null;
    } catch (_) {
      return null;
    }
  }

  function saveCachedBootstrap(data) {
    try {
      sessionStorage.setItem(BOOTSTRAP_CACHE_KEY, JSON.stringify(data));
    } catch (_) {}
  }

  function closeSidebarIfOpen() {
    const sidebar = document.getElementById('amz-sidebar');
    const overlay = document.getElementById('amz-sidebar-overlay');
    if (sidebar && sidebar.classList.contains('active')) {
      sidebar.classList.remove('active');
      if (overlay) overlay.classList.remove('active');
      document.body.style.overflow = '';
    }
  }

  function navigateTo(url) {
    if (!url || _isNavigating) return;
    if (url.startsWith('#')) {
      const target = url.length > 1 ? document.querySelector(url) : null;
      if (target) {
        closeSidebarIfOpen();
        target.scrollIntoView({ behavior: REDUCED_MOTION() ? 'auto' : 'smooth', block: 'start' });
      }
      return;
    }
    if (REDUCED_MOTION()) {
      window.location.href = url;
      return;
    }
    let resolved;
    try {
      resolved = new URL(url, window.location.href);
    } catch (_) {
      window.location.href = url;
      return;
    }
    // Same URL with only hash change
    if (resolved.origin === window.location.origin &&
        resolved.pathname === window.location.pathname &&
        resolved.search === window.location.search &&
        resolved.hash) {
      const el = document.querySelector(resolved.hash);
      if (el) {
        closeSidebarIfOpen();
        el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        history.pushState(null, '', resolved.hash);
        return;
      }
    }

    _isNavigating = true;
    closeSidebarIfOpen();
    startProgressBar();
    document.body.classList.add('kavs-page-leaving');

    window.setTimeout(() => {
      window.location.href = resolved.href;
    }, 145);

    // Safety reset in case navigation is cancelled
    window.setTimeout(() => {
      _isNavigating = false;
      document.body.classList.remove('kavs-page-leaving');
      finishProgressBar();
    }, 2600);
  }

  function shouldInterceptLink(link, event) {
    if (!link || event.defaultPrevented) return false;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return false;
    if (link.hasAttribute('download') || link.hasAttribute('data-no-transition')) return false;
    const target = (link.getAttribute('target') || '').toLowerCase();
    if (target && target !== '_self') return false;
    if (link.classList.contains('js-kavs-logout') || link.classList.contains('js-card-wish') || link.classList.contains('js-quick-cart')) {
      return false;
    }
    const rawHref = (link.getAttribute('href') || '').trim();
    if (!rawHref || rawHref === '#' || rawHref.startsWith('#') ||
        rawHref.startsWith('mailto:') || rawHref.startsWith('tel:') || rawHref.startsWith('javascript:')) {
      return false;
    }
    let url;
    try {
      url = new URL(link.href, window.location.href);
    } catch (_) {
      return false;
    }
    if (url.origin !== window.location.origin) return false;
    // Skip manager dashboard cross-shell jumps & same exact URL
    if (url.pathname.includes('/manager/')) return false;
    if (url.href === window.location.href) return false;
    return true;
  }

  function spawnRipple(target, event) {
    if (REDUCED_MOTION() || !target || !event) return;
    if (window.getComputedStyle(target).display === 'inline') return;
    const rect = target.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    target.classList.add('kavs-ripple-host');
    const size = Math.max(rect.width, rect.height);
    const ripple = document.createElement('span');
    ripple.className = 'kavs-ripple';
    ripple.style.width = `${size}px`;
    ripple.style.height = `${size}px`;
    ripple.style.left = `${(event.clientX || rect.left + rect.width / 2) - rect.left - size / 2}px`;
    ripple.style.top = `${(event.clientY || rect.top + rect.height / 2) - rect.top - size / 2}px`;
    target.appendChild(ripple);
    window.setTimeout(() => ripple.remove(), 600);
  }

  function initInitialReveal() {
    if (REDUCED_MOTION()) return;
    const main = document.querySelector('main');
    if (!main) return;

    const SELECTOR = '.product-card, .amz-item-card, .category-circle-item, .glass-card, .faq-item, .byob-cat-btn, .byob-prod-card, .byob-section-card';
    let allowStagger = true;
    let revealedCount = 0;

    function tagNodes(root) {
      if (!allowStagger || !root || !root.querySelectorAll) return;
      const items = [];
      if (root.matches && root.matches(SELECTOR)) items.push(root);
      root.querySelectorAll(SELECTOR).forEach((el) => items.push(el));
      items.forEach((el) => {
        if (el.dataset.kavsRevealed === '1' || el.closest('#kavsHeroCarousel')) return;
        el.dataset.kavsRevealed = '1';
        const delay = Math.min(revealedCount, 10) * 32;
        revealedCount += 1;
        el.style.setProperty('--kavs-reveal-delay', `${delay}ms`);
        el.classList.add('kavs-reveal-item');
        window.setTimeout(() => el.classList.remove('kavs-reveal-item'), delay + 460);
      });
    }

    tagNodes(main);

    const observer = new MutationObserver((mutations) => {
      if (!allowStagger) {
        observer.disconnect();
        return;
      }
      mutations.forEach((m) => {
        m.addedNodes.forEach((node) => {
          if (node && node.nodeType === 1) tagNodes(node);
        });
      });
    });
    observer.observe(main, { childList: true, subtree: true });

    // End initial reveal window so 2s live-sync updates stay completely calm
    window.setTimeout(() => {
      allowStagger = false;
      observer.disconnect();
    }, 1600);
  }

  function initSmoothTransitions() {
    if (window._kavsTransitionsBound) return;
    window._kavsTransitionsBound = true;

    ensureProgressBar();
    initInitialReveal();

    // Restore clean visual state when returning via browser Back/Forward cache
    window.addEventListener('pageshow', () => {
      _isNavigating = false;
      document.body.classList.remove('kavs-page-leaving');
      finishProgressBar();
    });

    // Smooth Escape close for sidebar drawer
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeSidebarIfOpen();
    });

    // Smooth ripple + internal link transition delegation
    document.addEventListener('click', (e) => {
      const rippleTarget = e.target.closest(
        '.btn-primary, .btn-secondary, .kavs-hero-btn, .amz-btn-yellow, .amz-btn-orange, .byob-add-btn, .byob-soft-btn, .byob-cat-btn, .amz-sidebar-item, .kavs-menu-btn'
      );
      if (rippleTarget) spawnRipple(rippleTarget, e);

      const link = e.target.closest('a[href]');
      if (!link) return;

      const rawHref = (link.getAttribute('href') || '').trim();
      if (rawHref.startsWith('#') && rawHref.length > 1) {
        const target = document.querySelector(rawHref);
        if (target) {
          e.preventDefault();
          closeSidebarIfOpen();
          target.scrollIntoView({ behavior: REDUCED_MOTION() ? 'auto' : 'smooth', block: 'start' });
        }
        return;
      }

      if (shouldInterceptLink(link, e)) {
        e.preventDefault();
        navigateTo(link.href);
      }
    });
  }

  async function initStorefrontShell(activePage = '') {
    ensureStorefrontHead();
    initSmoothTransitions();

    // Paint cached shell immediately on frame 1 to eliminate header/footer pop-in
    const cachedBoot = readCachedBootstrap();
    if (cachedBoot) {
      window.KAVS_BOOTSTRAP = cachedBoot;
      renderHeader(cachedBoot, activePage);
      renderFooter(cachedBoot.footer);
    }

    try {
      const bootstrap = await window.KavsAPI.get('/api/bootstrap/');
      window.KAVS_BOOTSTRAP = bootstrap;
      saveCachedBootstrap(bootstrap);

      const cachedSig = cachedBoot ? JSON.stringify(cachedBoot) : null;
      const freshSig = JSON.stringify(bootstrap);
      if (!cachedBoot || cachedSig !== freshSig) {
        const searchVal = document.querySelector('#kavsHeader .kavs-search-input')?.value;
        const headerInputActive = document.activeElement && document.getElementById('kavsHeader')?.contains(document.activeElement);
        const sidebarOpen = Boolean(document.querySelector('#amz-sidebar.active, .kavs-sidebar.active'));
        if (!headerInputActive && !sidebarOpen) {
          renderHeader(bootstrap, activePage);
          if (searchVal) {
            const inp = document.querySelector('#kavsHeader .kavs-search-input');
            if (inp) inp.value = searchVal;
          }
        } else {
          window.KavsShell.updateCartBadge(bootstrap.cart_count);
        }
        renderFooter(bootstrap.footer);
      }

      if (!window._kavsCardEventsBound) {
        window._kavsCardEventsBound = true;
        document.addEventListener('click', async (e) => {
          const quickBtn = e.target.closest('.js-quick-cart');
          if (quickBtn) {
            const pid = quickBtn.dataset.productId;
            quickBtn.disabled = true;
            try {
              const res = await window.KavsAPI.post(`/api/cart/add/${pid}/`, { quantity: 1 });
              window.KavsShell.updateCartBadge(res.cart_count);
              window.KavsAPI.showToast('Added product to cart!', 'success');
            } catch (err) {
              window.KavsAPI.showToast(err.message, 'error');
            } finally {
              quickBtn.disabled = false;
            }
            return;
          }

          const wishBtn = e.target.closest('.js-card-wish');
          if (wishBtn) {
            e.preventDefault();
            const pid = wishBtn.dataset.productId;
            try {
              const res = await window.KavsAPI.post(`/api/wishlist/toggle/${pid}/`, {});
              const icon = wishBtn.querySelector('i');
              if (res.in_wishlist) {
                wishBtn.classList.add('active');
                wishBtn.style.color = 'var(--accent-gold)';
                if (icon) { icon.classList.remove('fa-regular'); icon.classList.add('fa-solid'); }
              } else {
                wishBtn.classList.remove('active');
                wishBtn.style.color = '#888';
                if (icon) { icon.classList.remove('fa-solid'); icon.classList.add('fa-regular'); }
              }
              wishBtn.classList.remove('kavs-heart-pop');
              void wishBtn.offsetWidth;
              wishBtn.classList.add('kavs-heart-pop');
            } catch (err) {
              window.KavsAPI.showToast(err.message, 'error');
            }
          }
        });
      }
      // Live 2s background sync for cart count, categories, and footer
      if (window.KavsAPI && typeof window.KavsAPI.startLiveSync === 'function') {
        window.KavsAPI.startLiveSync(
          () => window.KavsAPI.get('/api/bootstrap/'),
          (nextBoot) => {
            window.KAVS_BOOTSTRAP = nextBoot;
            saveCachedBootstrap(nextBoot);
            window.KavsShell.updateCartBadge(nextBoot.cart_count);
            const headerInputActive = document.activeElement && document.getElementById('kavsHeader')?.contains(document.activeElement);
            const sidebarOpen = Boolean(document.querySelector('#amz-sidebar.active, .kavs-sidebar.active'));
            if (!headerInputActive && !sidebarOpen) {
              const searchVal = document.querySelector('#kavsHeader .kavs-search-input')?.value;
              renderHeader(nextBoot, activePage);
              if (searchVal) {
                const inp = document.querySelector('#kavsHeader .kavs-search-input');
                if (inp) inp.value = searchVal;
              }
            }
            renderFooter(nextBoot.footer);
          },
          { intervalMs: 2000, initialData: bootstrap }
        );
      }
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
    navigateTo,
    updateCartBadge(count) {
      const badge = document.getElementById('navCartBadge');
      if (!badge || count === undefined) return;
      const nextText = String(count);
      const changed = badge.textContent !== nextText;
      badge.textContent = nextText;
      if (changed) {
        badge.classList.remove('kavs-badge-pop');
        void badge.offsetWidth;
        badge.classList.add('kavs-badge-pop');
      }
    },
  };
})(window);
