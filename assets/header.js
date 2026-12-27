(async function () {
  const DEFAULT_CFG = {
    site_title: 'Mini g-UIP',
    brand_badge: 'GU',
    accent_color: '#c29d59',
    footer_text: 'Powered by Mini g-UIP',
    nav: [
      { label: 'Domov', href: 'index.html' },
      { label: 'Slovník', href: 'slovnik.html' },
      { label: 'Preklady', href: 'preklady/index.html' },
      { label: 'Editor', href: 'editor.html' }
    ],
    cloudflare_access_logout: false,
    local_admin_enabled: true
  };

  // Zistenie relatívneho prefixu (ak sme v podpriečinku, napr. /preklady/ alebo /admin/)
  const path = window.location.pathname || '';
  const isSub = /\/(preklady|admin|dni)\//.test(path);
  const prefix = isSub ? '../' : '';

  async function loadConfig() {
    for (const candidate of ['site_config.json', 'site_config.example.json']) {
      try {
        const res = await fetch(prefix + candidate, { cache: 'no-store' });
        if (res.ok) {
          const data = await res.json();
          return Object.assign({}, DEFAULT_CFG, data);
        }
      } catch (_) {}
    }
    return DEFAULT_CFG;
  }

  const cfg = await loadConfig();

  // Nastavenie akcentovej farby cez CSS premennú
  if (cfg.accent_color) {
    document.documentElement.style.setProperty('--accent', cfg.accent_color);
  }

  const headerHost = document.getElementById('site-header');
  if (headerHost) {
    const navLinks = (cfg.nav || []).map(item => {
      const href = /^https?:\/\//.test(item.href) ? item.href : prefix + item.href;
      return `<a href="${href}">${item.label}</a>`;
    });

    // Lokálny Admin odkaz iba v lokálnej sieti / localhost
    const host = window.location.hostname || '';
    const isLocal = host === 'localhost' || host === '127.0.0.1' || /^192\.168\./.test(host) || /^10\./.test(host) || /^100\./.test(host) || location.protocol === 'file:';
    if (cfg.local_admin_enabled && isLocal) {
      navLinks.push(`<a href="${prefix}admin/mini_uip.html">Admin</a>`);
    }

    const logoutHtml = cfg.cloudflare_access_logout
      ? `<a href="/cdn-cgi/access/logout" class="nav-logout" id="cf-logout-link">Odhlásiť</a>`
      : '';

    headerHost.innerHTML = `
      <header class="site-header">
        <div class="site-header-inner">
          <a class="brand" href="${prefix}index.html">
            <span class="brand-badge">${cfg.brand_badge || 'GU'}</span>
            <span class="brand-title">${cfg.site_title || 'Mini g-UIP'}</span>
          </a>
          <form class="search-box" action="${prefix}hladat.html" method="get">
            <input type="search" name="q" placeholder="Hľadať..." aria-label="Hľadať">
            <button type="submit" aria-label="Hľadať">🔍</button>
          </form>
          <nav class="site-nav mini-guip-nav-wrap">
            ${navLinks.join('\n            ')}
            ${logoutHtml}
          </nav>
        </div>
      </header>
    `;
  }

  const footerEl = document.querySelector('footer');
  if (footerEl && cfg.footer_text && !footerEl.dataset.custom) {
    footerEl.textContent = cfg.footer_text;
  }
})();
