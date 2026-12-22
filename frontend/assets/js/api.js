(function (window) {
  'use strict';

  const DEFAULT_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_PROTO = window.location.protocol === 'https:' ? 'https:' : 'http:';
  const IS_LOCAL = DEFAULT_HOST === 'localhost' || DEFAULT_HOST === '127.0.0.1';
  const PRODUCTION_API_BASE = 'https://kavs-gift-studio-backend-50049308824.development.catalystappsail.in';
  const API_BASE = (
    window.KAVS_API_BASE ||
    localStorage.getItem('kavs_api_base') ||
    (IS_LOCAL ? `${DEFAULT_PROTO}//${DEFAULT_HOST}:8000` : PRODUCTION_API_BASE)
  ).replace(/\/+$/, '');

  const CUSTOMER_TOKEN_KEY = 'kavs_customer_token';
  const MANAGER_TOKEN_KEY = 'kavs_manager_token';
  const GUEST_CART_KEY = 'kavs_guest_cart_id';

  function getGuestCartId() {
    let id = localStorage.getItem(GUEST_CART_KEY);
    if (!id) {
      id = 'guest_' + Math.random().toString(36).slice(2) + Date.now().toString(36);
      localStorage.setItem(GUEST_CART_KEY, id);
    }
    return id;
  }

  function getToken(scope) {
    if (scope === 'manager') {
      return localStorage.getItem(MANAGER_TOKEN_KEY) || '';
    }
    return localStorage.getItem(CUSTOMER_TOKEN_KEY) || '';
  }

  function setToken(scope, token) {
    const key = scope === 'manager' ? MANAGER_TOKEN_KEY : CUSTOMER_TOKEN_KEY;
    if (token) {
      localStorage.setItem(key, token);
    } else {
      localStorage.removeItem(key);
    }
  }

  async function request(path, options = {}) {
    const {
      method = 'GET',
      body = null,
      scope = 'customer',
      headers = {},
    } = options;

    const url = path.startsWith('http') ? path : `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`;
    const finalHeaders = Object.assign({}, headers, {
      'X-Guest-Cart-Id': getGuestCartId(),
    });

    const token = getToken(scope);
    if (token) {
      finalHeaders['Authorization'] = `Bearer ${token}`;
    }

    let finalBody = body;
    if (body && !(body instanceof FormData) && typeof body === 'object') {
      finalHeaders['Content-Type'] = 'application/json';
      finalBody = JSON.stringify(body);
    }

    const resp = await fetch(url, {
      method,
      headers: finalHeaders,
      body: finalBody,
      credentials: 'include',
      cache: 'no-store',
    });

    const contentType = resp.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await resp.json() : { raw: await resp.text() };

    if (!resp.ok || data.success === false) {
      const err = new Error(data.message || `Request failed (${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function mediaUrl(path, opts) {
    if (!path) return '';
    if (path.startsWith('data:')) {
      return path;
    }
    if (path.startsWith('http://') || path.startsWith('https://')) {
      if (path.includes('ik.imagekit.io') && !(opts && opts.raw) && !path.includes('?tr=') && !path.includes('&tr=')) {
        const parts = [];
        if (opts && opts.w) parts.push(`w-${opts.w}`);
        if (opts && opts.h) parts.push(`h-${opts.h}`);
        if (opts && opts.fo) parts.push(`fo-${opts.fo}`);
        if (!opts || (!opts.w && !opts.h)) {
          parts.push('w-800', 'c-at_max');
        }
        parts.push(`f-${(opts && opts.f) || 'webp'}`);
        parts.push(`q-${(opts && opts.q) || '85'}`);
        const sep = path.includes('?') ? '&' : '?';
        return `${path}${sep}tr=${parts.join(',')}`;
      }
      return path;
    }
    return `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`;
  }

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatINR(value) {
    const num = Number(value || 0);
    return '₹' + num.toFixed(2);
  }

  function showToast(message, type = 'info') {
    let stack = document.getElementById('kavsToastStack');
    if (!stack) {
      stack = document.createElement('div');
      stack.id = 'kavsToastStack';
      stack.className = 'kavs-toast-stack';
      document.body.appendChild(stack);
    }
    const toast = document.createElement('div');
    toast.className = `kavs-toast ${type === 'error' ? 'is-error' : type === 'success' ? 'is-success' : ''}`;
    toast.innerHTML = `<span>${escapeHtml(message)}</span><button type="button" style="background:none;border:none;color:#fff;font-size:1.1rem;cursor:pointer;">&times;</button>`;
    function dismissToast() {
      if (!toast.parentNode || toast.classList.contains('is-hiding')) return;
      toast.classList.add('is-hiding');
      setTimeout(() => { if (toast.parentNode) toast.remove(); }, 230);
    }
    toast.querySelector('button').addEventListener('click', dismissToast);
    stack.appendChild(toast);
    setTimeout(dismissToast, 4200);
  }

  function mapStoreUrl(rawUrl) {
    if (!rawUrl) return '#';
    if (
      rawUrl.startsWith('http://') ||
      rawUrl.startsWith('https://') ||
      rawUrl.startsWith('mailto:') ||
      rawUrl.startsWith('tel:') ||
      rawUrl.startsWith('#')
    ) {
      return rawUrl;
    }
    const [pathOnly, qs] = rawUrl.split('?');
    const query = qs ? `?${qs}` : '';
    const map = {
      '/': 'index.html',
      '/shop/': 'shop.html',
      '/categories/': 'categories.html',
      '/build-your-own-box/': 'build-box.html',
      '/ai-gift-finder/': 'ai-finder.html',
      '/profile/': 'profile.html',
      '/my-orders/': 'orders.html',
      '/orders/': 'orders.html',
      '/reminders/': 'reminders.html',
      '/faq/': 'faq.html',
      '/contact/': 'contact.html',
      '/cart/': 'cart.html',
      '/checkout/': 'checkout.html',
      '/wishlist/': 'wishlist.html',
      '/login/': 'login.html',
      '/register/': 'register.html',
    };
    if (map[pathOnly]) return map[pathOnly] + query;
    const prodMatch = pathOnly.match(/^\/product\/([^/]+)\/$/);
    if (prodMatch) return `product.html?slug=${encodeURIComponent(prodMatch[1])}`;
    return rawUrl;
  }

  function queryParam(name) {
    return new URLSearchParams(window.location.search).get(name) || '';
  }

  const FALLBACK_GIFT_SVG =
    'data:image/svg+xml;charset=UTF-8,' +
    encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320" viewBox="0 0 320 320">' +
        '<rect width="320" height="320" rx="18" fill="#FBF8F3"/>' +
        '<rect x="18" y="18" width="284" height="284" rx="14" fill="none" stroke="#E5D4B3" stroke-width="2" stroke-dasharray="6 6"/>' +
        '<g transform="translate(110 92)" fill="none" stroke="#C2A26F" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">' +
          '<rect x="12" y="42" width="76" height="66" rx="8" fill="#FAF3E6"/>' +
          '<rect x="6" y="28" width="88" height="18" rx="5" fill="#F5E9D3"/>' +
          '<line x1="50" y1="28" x2="50" y2="108"/>' +
          '<path d="M50 28 C38 8, 18 12, 24 28 Z" fill="#FAF3E6"/>' +
          '<path d="M50 28 C62 8, 82 12, 76 28 Z" fill="#FAF3E6"/>' +
        '</g>' +
        '<text x="160" y="242" text-anchor="middle" font-family="Georgia,serif" font-size="16" fill="#8A6529">Kavs Gift Studio</text>' +
      '</svg>'
    );

  // Gracefully replace any broken remote/legacy images with a luxury studio placeholder
  window.addEventListener(
    'error',
    function (event) {
      const target = event && event.target;
      if (!target || target.tagName !== 'IMG' || target.dataset.kavsFallbackApplied === '1') {
        return;
      }
      target.dataset.kavsFallbackApplied = '1';
      target.src = FALLBACK_GIFT_SVG;
      target.style.objectFit = 'contain';
    },
    true
  );

  /**
   * Poll an async loader every 2 seconds (only when tab is visible) and call onChange
   * strictly when the JSON snapshot actually changed — avoiding flicker or scroll reset.
   */
  function startLiveSync(fetchFn, onChange, options = {}) {
    const intervalMs = Math.max(1500, Number(options.intervalMs || 2000));
    const shouldSkip = typeof options.shouldSkip === 'function' ? options.shouldSkip : () => false;
    let lastSig = options.initialData !== undefined ? JSON.stringify(options.initialData) : null;
    let inFlight = false;
    let stopped = false;

    async function tick() {
      if (stopped || inFlight || document.visibilityState === 'hidden' || shouldSkip()) {
        return;
      }
      inFlight = true;
      try {
        const nextData = await fetchFn();
        if (stopped || shouldSkip()) return;
        const nextSig = JSON.stringify(nextData);
        if (lastSig === null || nextSig !== lastSig) {
          const isInitial = lastSig === null;
          lastSig = nextSig;
          if (!isInitial) {
            await onChange(nextData);
          }
        }
      } catch (_) {
        // Silent background retry on next 2s tick
      } finally {
        inFlight = false;
      }
    }

    const timerId = window.setInterval(tick, intervalMs);
    function onVisChange() {
      if (document.visibilityState === 'visible') {
        tick();
      }
    }
    document.addEventListener('visibilitychange', onVisChange);

    return {
      stop() {
        stopped = true;
        window.clearInterval(timerId);
        document.removeEventListener('visibilitychange', onVisChange);
      },
      updateSnapshot(data) {
        try {
          lastSig = JSON.stringify(data);
        } catch (_) {}
      },
      trigger: tick,
    };
  }

  window.KavsAPI = {
    API_BASE,
    request,
    get: (path, scope = 'customer') => request(path, { method: 'GET', scope }),
    post: (path, body, scope = 'customer') => request(path, { method: 'POST', body, scope }),
    del: (path, scope = 'customer') => request(path, { method: 'DELETE', scope }),
    getToken,
    setToken,
    getGuestCartId,
    mediaUrl,
    escapeHtml,
    formatINR,
    showToast,
    mapStoreUrl,
    queryParam,
    startLiveSync,
    FALLBACK_GIFT_SVG,
  };
})(window);
