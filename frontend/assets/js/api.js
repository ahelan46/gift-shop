(function (window) {
  'use strict';

  const DEFAULT_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_PROTO = window.location.protocol === 'https:' ? 'https:' : 'http:';
  const IS_LOCAL = DEFAULT_HOST === 'localhost' || DEFAULT_HOST === '127.0.0.1';
  const PRODUCTION_API_BASE = 'https://gift-shop-sqy7.onrender.com';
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
    toast.querySelector('button').addEventListener('click', () => toast.remove());
    stack.appendChild(toast);
    setTimeout(() => { if (toast.parentNode) toast.remove(); }, 4200);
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
  };
})(window);
