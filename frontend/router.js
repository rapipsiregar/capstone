/**
 * Sensereine page addresses: /{brand}/produk and /{brand}/produk/{product}-review, browser history,
 * and redirects for the old #/ links (<= 256 LOC). The server decides which brand or product an address means.
 */
(function () {
  let routeSeq = 0;

  function slugify(text) {
    return String(text ?? '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  }
  function brandHref(brand) { return brand ? `/${slugify(brand)}/produk` : '/'; }
  function productHref(brand, product) { return `${brandHref(brand)}/${slugify(product)}-review`; }

  function oldLinkTarget(hash) {
    const [page, query] = hash.slice(2).split('?');
    const params = new URLSearchParams(query || '');
    if (page === 'product' && params.get('brand')) return productHref(params.get('brand'), params.get('product'));
    return page === 'brand' ? brandHref(params.get('name')) : '/';
  }

  function show(viewId) {
    ['viewHome', 'viewBrand', 'viewProduct', 'viewMissing'].forEach(id => { document.getElementById(id).hidden = id !== viewId; });
    // Only the visible page may hold an h1
    if (viewId !== 'viewHome') document.getElementById('homeTitleSlot').innerHTML = '';
    if (viewId !== 'viewBrand') document.getElementById('brandTitleSlot').innerHTML = '';
    if (viewId !== 'viewProduct') document.getElementById('productHeader').innerHTML = '';
  }

  function showMissing(title, text, canRetry) {
    show('viewMissing');
    document.title = `${title} | Sensereine`;
    document.getElementById('missingTitle').textContent = title;
    document.getElementById('missingText').textContent = text;
    document.getElementById('btnRetryPage').hidden = !canRetry;
  }

  function showHome() {
    show('viewHome');
    document.getElementById('homeTitleSlot').innerHTML = '<h1>Brand UMKM Kosmetik Halal</h1>';
    document.title = 'Sensereine | Brand UMKM Kosmetik Halal';
    window.Sensereine.loadHomeBrands();
  }

  function showBrand(brand) {
    const { brandState, loadBrandView } = window.Sensereine;
    show('viewBrand');
    if (brandState.brand !== brand) {
      Object.assign(brandState, { brand, search: '', category: 'ALL', sort: 'reviews', page: 1 });
      document.getElementById('brandFilterForm').reset();
    }
    document.title = `${brand} | Sensereine`;
    window.scrollTo(0, 0);
    loadBrandView();
  }

  async function route() {
    const seq = ++routeSeq;
    if (location.hash.startsWith('#/')) history.replaceState(null, '', oldLinkTarget(location.hash));
    if (location.pathname === '/') { showHome(); return; }
    try {
      const page = await window.Sensereine.apiGet(`/page?path=${encodeURIComponent(location.pathname)}`);
      if (seq !== routeSeq) return;
      if (page.path !== location.pathname) history.replaceState(null, '', page.path);
      if (page.product_name) {
        show('viewProduct');
        window.scrollTo(0, 0);
        window.Sensereine.openProduct(page.brand_name, page.product_name);
      } else {
        showBrand(page.brand_name);
      }
    } catch (err) {
      if (seq !== routeSeq) return;
      if (err.message === 'HTTP 404') showMissing('Halaman tidak ditemukan', 'Brand atau produk pada alamat ini tidak ada di katalog. Periksa kembali alamatnya, atau pilih dari daftar brand.', false);
      else showMissing('Halaman gagal dimuat', `Server belum menjawab (${err.message}).`, true);
    }
  }

  function navigate(path) {
    if (path !== location.pathname) history.pushState(null, '', path);
    route();
  }

  function onLinkClick(e) {
    const link = e.target.closest('a[href]');
    if (!link || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (link.target || link.origin !== location.origin || !/^\/($|[^/]+\/produk(\/|$))/.test(link.pathname)) return;
    e.preventDefault();
    navigate(link.pathname);
  }

  window.Sensereine = Object.assign(window.Sensereine || {}, { brandHref, productHref, navigate });

  document.addEventListener('DOMContentLoaded', () => {
    document.addEventListener('click', onLinkClick);
    document.getElementById('btnRetryPage').addEventListener('click', route);
    window.addEventListener('popstate', route);
    route();
  });
})();
