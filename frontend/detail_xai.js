/**
 * CHARM Level 3 Product Detail (Top Trust Conclusion + Halal/BPOM Conclusion +
 * Bottom Per-Review Trust Determiners) & 3-Level Hash Router (<= 256 LOC).
 */
(function () {
  const detailState = { brand: '', product: '', trust: '', claimOnly: false, page: 1 };

  function dominantProductTrust(tc) {
    const hi = tc['High Trust'] || 0, mod = tc['Moderate Trust'] || 0, lo = tc['Low Trust'] || 0;
    if (hi >= mod && hi >= lo) return 'High Trust';
    return mod >= lo ? 'Moderate Trust' : 'Low Trust';
  }

  function buildReviewReason(r, esc) {
    if (r.xai_summary) return esc(r.xai_summary);
    const q = arr => arr.slice(0, 3).map(w => `"${esc(w)}"`).join(', ');
    if (r.trust_label === 'Low Trust') {
      return r.top_low_words && r.top_low_words.length
        ? `Kata kunci keluhan atau keraguan: ${q(r.top_low_words)}.`
        : 'Alasan keluhan atau keraguan: ulasan menyampaikan ketidakcocokan efek pemakaian.';
    }
    if (r.trust_label === 'Moderate Trust') {
      const hi = r.top_high_words && r.top_high_words.length ? q(r.top_high_words) : '';
      const lo = r.top_low_words && r.top_low_words.length ? q(r.top_low_words) : '';
      if (hi && lo) return `Ulasan campuran: positif pada ${hi} · catatan pada ${lo}.`;
      if (lo) return `Catatan penahan kepercayaan: ${lo}.`;
      return hi ? `Kepercayaan sedang: apresiasi pada ${hi} dengan penilaian cukup.` : 'Kepercayaan sedang: pembeli menilai produk cukup baik namun belum menonjol.';
    }
    return r.top_high_words && r.top_high_words.length
      ? `Kata kunci kepercayaan tinggi: ${q(r.top_high_words)}.`
      : 'Alasan kepercayaan tinggi: ulasan menyampaikan kepuasan pemakaian tanpa keluhan.';
  }

  async function loadProductDetail() {
    const { esc, fmt, trustTagClass, maskAuthor, cleanSkinType, renderAspectTags, apiGet, renderPager } = window.CHARM;
    const hdr = document.getElementById('productHeader');
    const conc = document.getElementById('productConclusions');
    const list = document.getElementById('reviewList');

    document.getElementById('crumbProdBrandLink').textContent = detailState.brand || 'Brand';
    document.getElementById('crumbProdBrandLink').href = detailState.brand
      ? `#/brand?name=${encodeURIComponent(detailState.brand)}` : '#/';
    document.getElementById('crumbProdName').textContent = detailState.product;

    window.CHARM.renderProductDimensionsLoading();
    list.innerHTML = '<div class="state-box">Memuat konklusi produk dan daftar ulasan pembeli...</div>';

    const qs = new URLSearchParams({ product: detailState.product, page: detailState.page, limit: 8 });
    if (detailState.brand) qs.set('brand', detailState.brand);
    if (detailState.trust) qs.set('trust_filter', detailState.trust);
    if (detailState.claimOnly) qs.set('claim_only', 'true');

    try {
      const data = await apiGet(`/product-detail?${qs}`);
      const info = data.product_info;
      const adv = data.umkm_advice;
      const tc = info.trust_counts || {};
      const dom = dominantProductTrust(tc);

      const brandHref = `#/brand?name=${encodeURIComponent(info.brand_name)}`;
      document.getElementById('crumbProdBrandLink').textContent = info.brand_name;
      document.getElementById('crumbProdBrandLink').href = brandHref;
      document.getElementById('crumbProdName').textContent = info.product_name;
      document.title = `${info.product_name} (${info.brand_name}) | CHARM`;

      const photoNote = info.photo ? '' : ' · Foto kemasan belum tersedia';
      const thumbHtml = info.photo ? `<img class="product-thumb" src="${esc(info.photo)}" alt="${esc(info.product_name)}" width="64" height="64" fetchpriority="high">` : '';
      hdr.innerHTML = `
        <div class="product-head-left">
          ${thumbHtml}
          <div>
            <p class="muted">${esc(info.brand_name)} · Kategori ${esc(info.category_name)}${photoNote}</p>
            <h1>${esc(info.product_name)}</h1>
          </div>
        </div>
        <span class="muted">Dihitung dari ${fmt(info.total_reviews)} ulasan pembeli produk ini</span>`;

      const halalStatus = info.halal_doubt_count > 0
        ? `Terdapat <b>${fmt(info.halal_doubt_count)} ulasan yang mempertanyakan kejelasan status Halal</b> di samping ${fmt(info.halal_affirmation_count)} ulasan positif Halal.`
        : (info.halal_affirmation_count > 0
          ? `Terdapat <b>${fmt(info.halal_affirmation_count)} ulasan pembeli yang mengapresiasi kehalalan produk</b> dan 0 ulasan yang meragukan kehalalannya.`
          : 'Pembeli belum banyak menuliskan pembahasan kehalalan secara langsung pada kolom ulasan produk ini.');

      conc.innerHTML = `
        <article class="panel">
          <div class="panel-head">
            <h2>Konklusi Tingkat Kepercayaan Pembeli</h2>
            <span class="tag ${trustTagClass(dom)}">Dominan ${esc(dom)}</span>
          </div>
          <div class="stat-strip-3">
            <div class="stat-cell">
              <span class="stat-lbl"><span class="dot dot-hi"></span>High Trust</span>
              <strong class="stat-val">${info.high_trust_pct}%</strong>
              <span class="stat-sub">${fmt(tc['High Trust'])} ulasan pembeli</span>
            </div>
            <div class="stat-cell">
              <span class="stat-lbl"><span class="dot dot-md"></span>Moderate Trust</span>
              <strong class="stat-val">${info.moderate_trust_pct}%</strong>
              <span class="stat-sub">${fmt(tc['Moderate Trust'])} ulasan pembeli</span>
            </div>
            <div class="stat-cell">
              <span class="stat-lbl"><span class="dot dot-lo"></span>Low Trust</span>
              <strong class="stat-val">${info.low_trust_pct}%</strong>
              <span class="stat-sub">${fmt(tc['Low Trust'])} ulasan pembeli</span>
            </div>
          </div>
          <div class="summary-stack">
            <p><b>Kekuatan utama produk:</b> ${esc(adv.high_trust_branding)}</p>
            <p><b>Catatan perbaikan untuk pelaku usaha:</b> ${esc(adv.low_trust_mitigation)}</p>
          </div>
        </article>

        <aside class="panel">
          <div class="panel-head">
            <h2>Konklusi Bahasan Halal &amp; BPOM</h2>
            <span class="muted">Dari teks ulasan produk ini</span>
          </div>
          <div class="stat-strip-2">
            <div class="stat-cell">
              <span class="stat-lbl">Menyebut Kehalalan</span>
              <strong class="stat-val">${fmt(info.halal_sentence_count)} ulasan</strong>
              <span class="stat-sub">${fmt(info.halal_affirmation_count)} positif · ${fmt(info.halal_doubt_count)} ragu</span>
            </div>
            <div class="stat-cell">
              <span class="stat-lbl">Menyebut Izin BPOM</span>
              <strong class="stat-val">${fmt(info.bpom_sentence_count)} ulasan</strong>
              <span class="stat-sub">${fmt(info.hazard_doubt_count)} bahasan keamanan bahan</span>
            </div>
          </div>
          <div class="summary-stack">
            <p><b>Persepsi Halal &amp; izin edar:</b> ${halalStatus}</p>
            <p><b>Saran komunikasi:</b> ${esc(adv.halal_branding_advice)}</p>
          </div>
        </aside>`;

      window.CHARM.renderProductDimensions(info.trust_dimensions || [], info.total_reviews);

      document.getElementById('productReviewsHeading').textContent =
        `Daftar Ulasan Pembeli Produk Ini (${fmt(data.filtered_reviews_count)} Ulasan)`;

      if (!data.reviews || !data.reviews.length) {
        list.innerHTML = '<div class="state-box">Tidak ada ulasan yang cocok dengan saringan ini.</div>';
        renderPager('reviewPager', 1, 0, '', () => {});
        return;
      }

      list.innerHTML = data.reviews.map(r => {
        const skin = cleanSkinType(r.skin_type ?? r.skin_profile);
        return `
          <article class="review-card">
            <div class="review-meta">
              <span><strong>${esc(maskAuthor(r.author))}</strong>${skin ? ` · ${esc(skin)}` : ''} · ${esc(r.source_platform)}</span>
              <div class="tag-row">
                <span class="tag ${trustTagClass(r.trust_label)}">${esc(r.trust_label)}</span>
                ${renderAspectTags(r.aspect_tags)}
              </div>
            </div>
            <p class="review-text">${r.highlighted_html}</p>
            <div class="review-reason">${buildReviewReason(r, esc)}</div>
          </article>`;
      }).join('');

      renderPager('reviewPager', data.page, data.total_pages, `${fmt(data.filtered_reviews_count)} ulasan`, pg => {
        detailState.page = pg;
        loadProductDetail();
      });
    } catch (err) {
      window.CHARM.renderProductDimensionsError(err.message, loadProductDetail);
      list.innerHTML = `<div class="state-box"><span>Gagal memuat rincian produk (${esc(err.message)}).</span><button type="button" class="btn btn-outline" id="btnRetryProd">Coba Lagi</button></div>`;
      document.getElementById('btnRetryProd')?.addEventListener('click', loadProductDetail);
    }
  }

  function route() {
    const hash = window.location.hash || '#/';
    const vHome = document.getElementById('viewHome');
    const vBrand = document.getElementById('viewBrand');
    const vProd = document.getElementById('viewProduct');
    const homeSlot = document.getElementById('homeTitleSlot');
    const brandSlot = document.getElementById('brandTitleSlot');
    const prodHdr = document.getElementById('productHeader');

    if (hash.startsWith('#/product?')) {
      homeSlot.innerHTML = ''; brandSlot.innerHTML = '';
      const params = new URLSearchParams(hash.slice('#/product?'.length));
      const nextBrand = params.get('brand') || '';
      const nextProd = params.get('product') || '';
      if (detailState.brand !== nextBrand || detailState.product !== nextProd) {
        Object.assign(detailState, { brand: nextBrand, product: nextProd, trust: '', claimOnly: false, page: 1 });
        document.getElementById('selDetailTrust').value = '';
        document.getElementById('chkDetailClaim').checked = false;
      }
      prodHdr.innerHTML = `<div><h1>${window.CHARM.esc(nextProd || 'Produk')}</h1></div>`;
      vHome.hidden = true; vBrand.hidden = true; vProd.hidden = false;
      window.scrollTo(0, 0);
      loadProductDetail();
    } else if (hash.startsWith('#/brand?')) {
      homeSlot.innerHTML = ''; prodHdr.innerHTML = '';
      const params = new URLSearchParams(hash.slice('#/brand?'.length));
      const bName = params.get('name') || '';
      if (window.CHARM.brandState.brand !== bName) {
        Object.assign(window.CHARM.brandState, { brand: bName, search: '', category: 'ALL', sort: 'reviews', page: 1 });
        document.getElementById('brandFilterForm').reset();
      }
      vHome.hidden = true; vBrand.hidden = false; vProd.hidden = true;
      document.title = `${bName || 'Brand'} | CHARM`;
      window.scrollTo(0, 0);
      window.CHARM.loadBrandView();
    } else {
      brandSlot.innerHTML = ''; prodHdr.innerHTML = '';
      homeSlot.innerHTML = '<h1>Brand UMKM Kosmetik Halal</h1>';
      document.title = 'CHARM | Brand UMKM Kosmetik Halal';
      vHome.hidden = false; vBrand.hidden = true; vProd.hidden = true;
      window.CHARM.loadHomeBrands();
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    window.CHARM.initDialogAndForms();
    document.getElementById('selDetailTrust').addEventListener('change', e => {
      detailState.trust = e.target.value;
      detailState.page = 1;
      loadProductDetail();
    });
    document.getElementById('chkDetailClaim').addEventListener('change', e => {
      detailState.claimOnly = e.target.checked;
      detailState.page = 1;
      loadProductDetail();
    });
    window.addEventListener('hashchange', route);
    route();
  });
})();
