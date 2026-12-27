(function () {
  
  const isLocal = /^(127\.0\.0\.1|localhost|192\.168\.|10\.)/.test(location.hostname);
  const adminLink = isLocal ? `<a href="${prefix}admin/mini_uip.html" style="font-size:0.9rem;">Admin</a>` : '';
  const isSubdir = location.pathname.includes('/dni/') || window.location.pathname.includes('/preklady/') || location.pathname.includes('/admin/');
  const prefix = isSubdir ? '../' : '';
  const csRoot = isSubdir ? '../../dist_rozcestnik_cs/index.html' : '../dist_rozcestnik_cs/index.html';
  const current = location.pathname.split('/').pop() || 'index.html';

  const navItems = [
    { href: 'index.html', label: 'Domov' },
    { href: 'pravidla_ws.html', label: 'Pravidlá' },
    { href: 'slovnik.html', label: 'Slovník' }, { label: 'Preklady', href: 'preklady/index.html' },
    { href: 'dokumentacia.html', label: 'Dokumentácia' },
    { href: 'admin/index.html', label: 'Editor' },
  ];

  const styleId = 'shared-header-style';
  if (!document.getElementById(styleId)) {
    const st = document.createElement('style');
    st.id = styleId;
    st.textContent = `
      html { scrollbar-gutter: stable; }
      body { margin: 0 !important; }
      header.shared-hdr { background:#fff; border-bottom:1px solid #ccc; position:sticky; top:0; z-index:40; width:100%; font-family:'Open Sans',system-ui,sans-serif; }
      header.shared-hdr *, header.shared-hdr *::before, header.shared-hdr *::after { box-sizing:border-box; }
      header.shared-hdr .hdr-inner { max-width:1180px; margin:0 auto; padding:10px 14px; display:flex; align-items:center; gap:10px; flex-wrap:wrap; box-sizing:border-box; }
      header.shared-hdr .brand { display:flex; align-items:center; gap:8px; text-decoration:none; color:#cea964; font-family:'Roboto',sans-serif; font-size:1.08rem; font-weight:500; white-space:nowrap; }
      header.shared-hdr .brand-mark { width:30px; height:30px; border-radius:50%; border:1.5px solid #857251; display:inline-flex; align-items:center; justify-content:center; font-size:0.7rem; font-weight:700; color:#857251; }
      header.shared-hdr .global-search { flex:1 1 160px; max-width:220px; display:flex; gap:4px; }
      header.shared-hdr .global-search input { width:100%; min-width:0; padding:5px 8px; font-size:0.84rem; border:1px solid #ccc; border-radius:2px; font-family:'Open Sans',sans-serif; color:#212121; }
      header.shared-hdr .global-search button { padding:5px 8px; font-size:0.82rem; background:#f7f4ee; color:#857251; border:1px solid #ccc; border-radius:2px; cursor:pointer; }
      header.shared-hdr nav { display:flex; align-items:center; gap:14px; flex-wrap:wrap; margin-left:auto; }
      header.shared-hdr nav a { text-decoration:none; color:#6a6a6a; font-family:'Open Sans',sans-serif; font-size:0.88rem; padding:3px 0; white-space:nowrap; }
      header.shared-hdr nav a:hover { color:#212121; }
      header.shared-hdr nav a.active { color:#212121; font-weight:700; border-bottom:2px solid #cea964; }
    `;
    document.head.appendChild(st);
  }

  const navHtml = navItems.map(item => {
    const active = isSubdir && location.pathname.includes('/admin/') ? item.href === 'admin/index.html' : current === item.href;
    return `<a href="${prefix}${item.href}" class="${active ? 'active' : ''}">${item.label}</a>`;
  }).join('');

  const mount = document.getElementById('site-header');
  if (!mount) return;
  mount.innerHTML = `
    <header class="shared-hdr">
      <div class="hdr-inner">
        <a class="brand" href="${csRoot}" title="CS Rozcestník">
          <span class="brand-mark">CS</span><span>Rozcestník</span>
        </a>
        <form id="site-search-form" class="global-search" role="search">
          <input type="search" id="site-search-input" placeholder="Hľadať v slovníku...">
          <button type="submit" title="Hľadať">🔍</button>
        </form>
        <nav>${navHtml}</nav>
      </div>
    </header>
  `;

  document.getElementById('site-search-form').addEventListener('submit', function (e) {
    e.preventDefault();
    const q = document.getElementById('site-search-input').value.trim();
    if (!q) return;
    const ql = q.toLowerCase();
    if (ql.includes('pravidl') || ql.includes('workshop') || ql.includes('roš') || ql.includes('ros')) {
      location.href = prefix + 'pravidla_ws.html';
      return;
    }
    location.href = prefix + 'hladat.html?q=' + encodeURIComponent(q);
  });

  // Odhlásenie iba na Cloudflare Zero Trust (lokálne a na bežnom hostingu sa nič nezobrazí)
  const _isLocalEnv = /^(127\.0\.0\.1|localhost|192\.168\.|10\.)/.test(location.hostname) || location.protocol === 'file:';
  if (!_isLocalEnv) {
    fetch('/api/me', { cache: 'no-store' })
      .then(r => (r.ok ? r.json() : null))
      .then(data => {
        if (data && data.user) {
          const nav = document.querySelector('header nav, .nav');
          if (!nav) return;
          const a = document.createElement('a');
          a.href = '/cdn-cgi/access/logout';
          a.textContent = 'Odhlásiť (' + data.user + ')';
          a.style.fontSize = '0.85rem';
          a.style.opacity = '0.85';
          nav.appendChild(a);
        }
      })
      .catch(() => {});
  }
})();
