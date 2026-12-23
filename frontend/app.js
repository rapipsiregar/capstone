/**
 * Sensereine Level 1 (Homepage Brand Directory), Level 2 (Brand Products & Reviews),
 * and Accessible Add-Product Dialog Controller (<= 256 LOC).
 */
const homeState = { search: '', category: 'ALL', page: 1 };
const brandState = { brand: '', search: '', category: 'ALL', sort: 'reviews', page: 1 };
let homeReqSeq = 0, brandReqSeq = 0;

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmt(n) { return Number(n || 0).toLocaleString('id-ID'); }
function fmtPct(val) { return val === null || val === undefined ? 'belum ada' : `${Number(val).toFixed(1).replace('.', ',')}%`; }
function trustTagClass(lbl) { return { 'High Trust': 'tag-hi', 'Moderate Trust': 'tag-md', 'Low Trust': 'tag-lo' }[lbl] || ''; }
function trustTag(lbl) { return `<span class="tag ${trustTagClass(lbl)}">${esc(lbl || 'Belum dianalisis')}</span>`; }
function maskAuthor(name) {
  const s = String(name ?? '').trim();
  if (!s || /^(pembeli|anonim|nan|none)$/i.test(s)) return 'Pem****';
  if (/\*+$/.test(s)) return s;
  return s.length <= 3 ? `${s}***` : `${s.slice(0, 3)}${'*'.repeat(s.length - 3)}`;
}
function cleanSkinType(raw) {
  const head = String(raw ?? '').split(',')[0].trim();
  return (!head || /\d|\b(under|over|tahun|thn|age|umum|nan|none)\b/i.test(head)) ? '' : head;
}
function renderAspectTags(tags) {
  const unique = [...new Set(Array.isArray(tags) ? tags : [])];
  return unique.map(t => `<span class="tag${t === 'Meragukan Halal' ? ' tag-lo' : ''}">${esc(t)}</span>`).join('');
}

// The server gives every page random data links that expire; an open page fetches new ones when needed.
function readDataLinks(doc) {
  const { links, expires_in } = JSON.parse(doc.querySelector('meta[name="data-links"]').content);
  return { links, renewAt: Date.now() + (expires_in - 60) * 1000 };
}
let dataLinks = readDataLinks(document), renewing = null;
function renewDataLinks() {
  renewing = renewing || fetch('/').then(async res => {
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dataLinks = readDataLinks(new DOMParser().parseFromString(await res.text(), 'text/html'));
  }).finally(() => { renewing = null; });
  return renewing;
}

async function apiGet(path) {
  const [name, query] = path.slice(1).split('?');
  const ask = () => fetch(`${dataLinks.links[name]}?${query}`);
  if (Date.now() > dataLinks.renewAt) await renewDataLinks();
  let res = await ask();
  if (res.headers.has('X-Renew-Links')) { await renewDataLinks(); res = await ask(); }
  if (res.status === 429) throw new Error('terlalu banyak permintaan, tunggu sebentar');
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function populateOptionsOnce(selectId, datalistId, items, defaultLabel) {
  const sel = selectId ? document.getElementById(selectId) : null;
  if (sel && sel.options.length <= 1 && items.length) {
    sel.innerHTML = `<option value="ALL">${esc(defaultLabel)}</option>` + items.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
  }
  const dl = datalistId ? document.getElementById(datalistId) : null;
  if (dl && !dl.children.length && items.length) {
    dl.innerHTML = items.map(v => `<option value="${esc(v)}"></option>`).join('');
  }
}

function renderPager(elId, page, totalPages, totalText, onPage) {
  const nav = document.getElementById(elId);
  if (!nav) return;
  if (totalPages <= 1) { nav.hidden = true; nav.innerHTML = ''; return; }
  nav.hidden = false;
  nav.innerHTML = `<span>Halaman ${fmt(page)} dari ${fmt(totalPages)} (${esc(totalText)})</span>
    <div class="toolbar-actions">
      <button type="button" class="btn btn-outline" ${page <= 1 ? 'disabled' : ''} data-pg="${page - 1}">Sebelumnya</button>
      <button type="button" class="btn btn-outline" ${page >= totalPages ? 'disabled' : ''} data-pg="${page + 1}">Berikutnya</button>
    </div>`;
  nav.querySelectorAll('button[data-pg]').forEach(b => b.addEventListener('click', () => onPage(Number(b.dataset.pg))));
}

async function loadHomeBrands() {
  const reqId = ++homeReqSeq;
  const grid = document.getElementById('brandGrid'), meta = document.getElementById('brandGridMeta');
  grid.innerHTML = '<div class="list-panel state-box">Memuat daftar UMKM Kosmetik Halal...</div>';
  const qs = new URLSearchParams({ page: homeState.page, limit: 15 });
  if (homeState.search) qs.set('search', homeState.search);
  if (homeState.category !== 'ALL') qs.set('category', homeState.category);

  try {
    const data = await apiGet(`/brands?${qs}`);
    if (reqId !== homeReqSeq) return;
    populateOptionsOnce('selHomeCategory', 'categoryListData', data.all_categories || [], 'Semua Kategori');
    populateOptionsOnce('', 'brandListData', data.all_brands || [], '');
    document.getElementById('selHomeCategory').value = homeState.category;

    if (!data.brands || !data.brands.length) {
      meta.textContent = '0 brand ditemukan';
      grid.innerHTML = '<div class="list-panel state-box"><span>Tidak ada brand yang cocok dengan pencarian ini.</span><button type="button" class="btn btn-outline" id="btnEmptyResetHome">Tampilkan Semua Brand</button></div>';
      document.getElementById('btnEmptyResetHome')?.addEventListener('click', () => {
        document.getElementById('homeFilterForm').reset();
        Object.assign(homeState, { search: '', category: 'ALL', page: 1 });
        loadHomeBrands();
      });
      renderPager('brandPager', 1, 0, '', () => {});
      return;
    }

    meta.textContent = `Menampilkan ${fmt(data.brands.length)} dari ${fmt(data.total_brands)} UMKM Kosmetik Halal`;
    grid.innerHTML = data.brands.map((b, idx) => {
      const href = window.Sensereine.brandHref(b.brand_name);
      const cats = (b.top_categories && b.top_categories.length) ? b.top_categories.join(', ') : 'Kosmetik Halal';
      const logoHtml = b.logo
        ? `<img class="brand-logo" src="${esc(b.logo)}" alt="Logo ${esc(b.brand_name)}"${idx < 2 ? ' fetchpriority="high"' : ''}>`
        : '<span class="muted">Logo belum tersedia</span>';
      return `<a class="brand-card" href="${esc(href)}">
        <div class="brand-logo-area">${logoHtml}</div>
        <div class="brand-card-head"><h2>${esc(b.brand_name)}</h2><p class="brand-card-cats">${esc(cats)}</p></div>
        <div class="brand-card-stats"><span><strong>${fmt(b.product_count)}</strong> produk</span><span><strong>${fmt(b.review_count)}</strong> ulasan</span></div>
      </a>`;
    }).join('');
    renderPager('brandPager', data.page, data.total_pages, `${fmt(data.total_brands)} brand`, pg => { homeState.page = pg; loadHomeBrands(); });
  } catch (err) {
    meta.textContent = 'Gagal memuat daftar brand.';
    grid.innerHTML = `<div class="list-panel state-box"><span>Gagal memuat daftar brand (${esc(err.message)}).</span><button type="button" class="btn btn-outline" id="btnRetryHome">Coba Lagi</button></div>`;
    document.getElementById('btnRetryHome')?.addEventListener('click', loadHomeBrands);
  }
}

async function loadBrandView() {
  const reqId = ++brandReqSeq;
  const bName = brandState.brand;
  document.getElementById('crumbBrandName').textContent = bName;
  document.getElementById('brandTitleSlot').innerHTML = `<h1>${esc(bName)}</h1>`;
  document.getElementById('brandProductsHeading').textContent = `Daftar Produk ${bName} & Penjelasan Kepercayaan Pembeli`;
  document.getElementById('brandReviewsHeading').textContent = `Ulasan Pembeli Terkait Brand ${bName}`;

  const pBox = document.getElementById('brandProductList'), rBox = document.getElementById('brandReviewList');
  pBox.innerHTML = '<div class="state-box">Memuat daftar produk dan penjelasan kepercayaan pembeli...</div>';
  rBox.innerHTML = '<div class="state-box">Memuat cuplikan ulasan pembeli...</div>';

  const qs = new URLSearchParams({ brand: bName, page: brandState.page, limit: 10, sort: brandState.sort });
  if (brandState.category !== 'ALL') qs.set('category', brandState.category);
  if (brandState.search) qs.set('search', brandState.search);

  try {
    const [pr, br] = await Promise.all([apiGet(`/products?${qs}`), apiGet(`/brand-reviews?brand=${encodeURIComponent(bName)}&limit=4`)]);
    if (reqId !== brandReqSeq) return;
    const selCat = document.getElementById('selBrandCategory'), cats = pr.brand_categories || [];
    selCat.innerHTML = `<option value="ALL">Semua Kategori</option>` + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
    selCat.value = cats.includes(brandState.category) ? brandState.category : 'ALL';

    document.getElementById('brandPageMeta').textContent = `${fmt(pr.brand_total_products)} produk tercatat · ${fmt(pr.brand_total_reviews)} ulasan pembeli. Klik salah satu produk untuk melihat konklusi kepercayaan, kehalalan/BPOM, dan seluruh ulasannya.`;
    document.getElementById('brandProductsCount').textContent = `${fmt(pr.total_products)} produk ditampilkan`;

    if (!pr.products || !pr.products.length) {
      pBox.innerHTML = '<div class="state-box">Tidak ada produk pada filter ini di dalam brand tersebut.</div>';
      renderPager('brandProductPager', 1, 0, '', () => {});
    } else {
      pBox.innerHTML = pr.products.map((p, idx) => {
        const href = window.Sensereine.productHref(p.brand_name, p.product_name);
        const domCnt = (p.trust_counts && p.trust_counts[p.dominant_trust]) || 0;
        const mediaHtml = p.photo
          ? `<img class="prod-row-thumb" src="${esc(p.photo)}" alt="${esc(p.product_name)}" width="120" height="150"${idx >= 3 ? ' loading="lazy"' : ''}>`
          : '<span class="prod-thumb-empty">Foto belum tersedia</span>';
        return `<a class="prod-row" href="${esc(href)}">
          ${mediaHtml}
          <div class="prod-main-body">
            <h3>${esc(p.product_name)}</h3>
            <div class="prod-meta">${esc(p.category_name)} · ${fmt(p.review_count)} ulasan</div>
            <div class="trust-wrap">
              <div class="trust-track"><div class="seg-hi" style="width:${p.high_trust_pct || 0}%"></div><div class="seg-md" style="width:${p.moderate_trust_pct || 0}%"></div><div class="seg-lo" style="width:${p.low_trust_pct || 0}%"></div></div>
              <div class="trust-nums"><span><strong>${fmtPct(p.high_trust_pct)}</strong> High</span><span>${fmtPct(p.moderate_trust_pct)} Moderate</span><span>${fmtPct(p.low_trust_pct)} Low</span></div>
            </div>
          </div>
          <div class="prod-explain">
            <div class="tag-row">
              <span class="tag ${trustTagClass(p.dominant_trust)}">${p.dominant_trust ? `Dominan: ${esc(p.dominant_trust)} (${fmt(domCnt)} ulasan)` : 'Belum dianalisis'}</span>
              ${p.halal_sentence_count > 0 ? `<span class="tag">${fmt(p.halal_sentence_count)} ulasan Halal</span>` : ''}
              ${p.bpom_sentence_count > 0 ? `<span class="tag">${fmt(p.bpom_sentence_count)} ulasan BPOM</span>` : ''}
            </div>
            <p>${esc(p.trust_explanation)}</p>
          </div>
        </a>`;
      }).join('');
      renderPager('brandProductPager', pr.page, pr.total_pages, `${fmt(pr.total_products)} produk`, pg => { brandState.page = pg; loadBrandView(); });
    }

    const revs = br.reviews || [];
    rBox.innerHTML = revs.length ? revs.map(r => {
      const pHref = window.Sensereine.productHref(bName, r.product_name);
      const skin = cleanSkinType(r.skin_type ?? r.skin_profile);
      return `<article class="review-card">
        <div class="review-meta">
          <span><strong>${esc(maskAuthor(r.author))}</strong>${skin ? ` · ${esc(skin)}` : ''} pada <a class="review-prod-link" href="${esc(pHref)}">${esc(r.product_name)}</a></span>
          <div class="tag-row">${trustTag(r.trust_label)}${renderAspectTags(r.aspect_tags)}</div>
        </div>
        <p class="review-text">${r.highlighted_html}</p>
      </article>`;
    }).join('') : '<div class="state-box">Belum ada ulasan yang tercatat untuk brand ini.</div>';
  } catch (err) {
    pBox.innerHTML = `<div class="state-box"><span>Gagal memuat halaman brand (${esc(err.message)}).</span><button type="button" class="btn btn-outline" id="btnRetryBrand">Coba Lagi</button></div>`;
    document.getElementById('btnRetryBrand')?.addEventListener('click', loadBrandView);
  }
}

function initDialogAndForms() {
  let homeTimer = null, brandTimer = null;
  document.getElementById('homeFilterForm').addEventListener('submit', e => e.preventDefault());
  document.getElementById('qBrandSearch').addEventListener('input', e => {
    const val = e.target.value.trim();
    clearTimeout(homeTimer);
    homeTimer = setTimeout(() => { Object.assign(homeState, { search: val, page: 1 }); loadHomeBrands(); }, 200);
  });
  document.getElementById('selHomeCategory').addEventListener('change', e => {
    Object.assign(homeState, { category: e.target.value, page: 1 });
    loadHomeBrands();
  });

  document.getElementById('brandFilterForm').addEventListener('submit', e => e.preventDefault());
  document.getElementById('qBrandProdSearch').addEventListener('input', e => {
    const val = e.target.value.trim();
    clearTimeout(brandTimer);
    brandTimer = setTimeout(() => { Object.assign(brandState, { search: val, page: 1 }); loadBrandView(); }, 200);
  });
  document.getElementById('selBrandCategory').addEventListener('change', e => {
    Object.assign(brandState, { category: e.target.value, page: 1 });
    loadBrandView();
  });
}

window.Sensereine = { homeState, brandState, esc, fmt, fmtPct, trustTagClass, trustTag, maskAuthor, cleanSkinType, renderAspectTags, apiGet, renderPager, loadHomeBrands, loadBrandView, initDialogAndForms };
