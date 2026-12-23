/**
 * CHARM Level 3 Product Detail (Top Trust Conclusion + Halal/BPOM Conclusion +
 * Bottom Per-Review Trust Determiners) & 3-Level Hash Router (<= 256 LOC).
 */
(function () {
  const detailState = { brand: '', product: '', trust: '', claimOnly: false, year: '', page: 1 };
  let detailReqSeq = 0;

  function buildReviewReason(r, esc) {
    if (r.xai_summary) return esc(r.xai_summary);
    if (!r.trust_label) return 'Ulasan ini belum dianalisis sistem.';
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
    const { esc, fmt, trustTag, maskAuthor, cleanSkinType, renderAspectTags, apiGet, renderPager } = window.CHARM;
    const reqId = ++detailReqSeq;
    const list = document.getElementById('reviewList');
    document.getElementById('productDimensionsPanel').hidden = false;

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
    window.CHARM.setPeriodQuery(qs, detailState.year);

    try {
      const data = await apiGet(`/product-detail?${qs}`);
      if (reqId !== detailReqSeq) return;
      const info = data.product_info;

      const brandHref = `#/brand?name=${encodeURIComponent(info.brand_name)}`;
      document.getElementById('crumbProdBrandLink').textContent = info.brand_name;
      document.getElementById('crumbProdBrandLink').href = brandHref;
      document.getElementById('crumbProdName').textContent = info.product_name;
      document.title = `${info.product_name} (${info.brand_name}) | CHARM`;

      window.CHARM.fillPeriodOptions(data.period.available_years, detailState.year);
      if (info.total_reviews) {
        window.CHARM.renderProductHeader(info, data.umkm_advice);
        window.CHARM.renderHalalConclusion(info, data.umkm_advice);
        window.CHARM.renderProductDimensions(info.trust_dimensions || [], info.total_reviews);
      } else {
        window.CHARM.renderEmptyPeriod(info, detailState.year, () => { Object.assign(detailState, { year: '', page: 1 }); loadProductDetail(); });
      }

      document.getElementById('productReviewsHeading').textContent =
        `Daftar Ulasan Pembeli Produk Ini (${fmt(data.filtered_reviews_count)} Ulasan)`;

      if (!data.reviews || !data.reviews.length) {
        list.innerHTML = `<div class="state-box">${info.total_reviews ? 'Tidak ada ulasan yang cocok dengan saringan ini.' : 'Belum ada ulasan pada periode ini.'}</div>`;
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
                ${trustTag(r.trust_label)}
                ${renderAspectTags(r.aspect_tags)}
              </div>
            </div>
            <p class="review-text">${r.highlighted_html}</p>
            <div class="review-reason">${buildReviewReason(r, esc)}</div>
            ${window.CHARM.certaintyHtml(r)}
            ${window.CHARM.reviewWordsHtml(r.review_id)}
          </article>`;
      }).join('');

      renderPager('reviewPager', data.page, data.total_pages, `${fmt(data.filtered_reviews_count)} ulasan`, pg => {
        detailState.page = pg;
        loadProductDetail();
      });
    } catch (err) {
      if (reqId !== detailReqSeq) return;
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
        Object.assign(detailState, { brand: nextBrand, product: nextProd, trust: '', claimOnly: false, year: '', page: 1 });
        document.getElementById('selPeriod').value = '';
        document.getElementById('selDetailTrust').value = '';
        document.getElementById('chkDetailClaim').checked = false;
      }
      window.CHARM.resetProductSummary(nextProd);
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
    document.getElementById('selPeriod').addEventListener('change', e => {
      Object.assign(detailState, { year: e.target.value, page: 1 });
      loadProductDetail();
    });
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
