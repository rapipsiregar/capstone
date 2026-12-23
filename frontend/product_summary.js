/**
 * CHARM Level 3 top panel: product photo, name, buyer trust verdict, and Halal/BPOM conclusion (<= 256 LOC).
 */
(function () {
  function dominantProductTrust(tc) {
    const hi = tc['High Trust'] || 0, mod = tc['Moderate Trust'] || 0, lo = tc['Low Trust'] || 0;
    if (hi >= mod && hi >= lo) return 'High Trust';
    return mod >= lo ? 'Moderate Trust' : 'Low Trust';
  }

  function trustCell(dot, label, pct, count, fmt) {
    return `<div class="stat-cell">
        <span class="stat-lbl"><span class="dot ${dot}"></span>${label}</span>
        <strong class="stat-val">${pct}%</strong>
        <span class="stat-sub">${fmt(count)} ulasan pembeli</span>
      </div>`;
  }

  function renderProductHeader(info, adv) {
    const { esc, fmt, trustTagClass } = window.CHARM;
    const tc = info.trust_counts || {};
    const dom = dominantProductTrust(tc);
    const photoHtml = info.photo
      ? `<div class="product-photo"><img class="product-thumb" src="${esc(info.photo)}" alt="Kemasan ${esc(info.product_name)}" fetchpriority="high"></div>` : '';
    const photoNote = info.photo ? '' : ' · Foto kemasan belum tersedia';
    const header = document.getElementById('productHeader');
    header.classList.toggle('no-photo', !info.photo);
    header.innerHTML = `
      ${photoHtml}
      <div class="product-title">
        <p class="muted">${esc(info.brand_name)} · Kategori ${esc(info.category_name)} · ${fmt(info.total_reviews)} ulasan pembeli${photoNote}</p>
        <h1>${esc(info.product_name)}</h1>
      </div>
      <div class="product-verdict">
        <div class="product-verdict-head">
          <h2>Konklusi Tingkat Kepercayaan Pembeli</h2>
          <span class="tag ${trustTagClass(dom)}">Dominan ${esc(dom)}</span>
        </div>
        <div class="stat-strip-3">
          ${trustCell('dot-hi', 'High Trust', info.high_trust_pct, tc['High Trust'], fmt)}
          ${trustCell('dot-md', 'Moderate Trust', info.moderate_trust_pct, tc['Moderate Trust'], fmt)}
          ${trustCell('dot-lo', 'Low Trust', info.low_trust_pct, tc['Low Trust'], fmt)}
        </div>
      </div>
      <div class="product-notes summary-stack">
        <p><b>Kekuatan utama produk:</b> ${esc(adv.high_trust_branding)}</p>
        <p><b>Catatan perbaikan untuk pelaku usaha:</b> ${esc(adv.low_trust_mitigation)}</p>
      </div>`;
  }

  function halalStatusHtml(info, fmt) {
    if (info.halal_doubt_count > 0) {
      return `Terdapat <b>${fmt(info.halal_doubt_count)} ulasan yang mempertanyakan kejelasan status Halal</b> di samping ${fmt(info.halal_affirmation_count)} ulasan positif Halal.`;
    }
    if (info.halal_affirmation_count > 0) {
      return `Terdapat <b>${fmt(info.halal_affirmation_count)} ulasan pembeli yang mengapresiasi kehalalan produk</b> dan 0 ulasan yang meragukan kehalalannya.`;
    }
    return 'Pembeli belum banyak menuliskan pembahasan kehalalan secara langsung pada kolom ulasan produk ini.';
  }

  function renderHalalConclusion(info, adv) {
    const { esc, fmt } = window.CHARM;
    document.getElementById('productConclusions').innerHTML = `
      <article class="panel">
        <div class="panel-head">
          <h2>Konklusi Bahasan Halal &amp; BPOM</h2>
          <span class="muted">Dari teks ulasan produk ini</span>
        </div>
        <div class="halal-body">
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
            <p><b>Persepsi Halal &amp; izin edar:</b> ${halalStatusHtml(info, fmt)}</p>
            <p><b>Saran komunikasi:</b> ${esc(adv.halal_branding_advice)}</p>
          </div>
        </div>
      </article>`;
  }

  function resetProductSummary(productName) {
    const header = document.getElementById('productHeader');
    header.classList.add('no-photo');
    header.innerHTML = `<div class="product-title"><h1>${window.CHARM.esc(productName || 'Produk')}</h1></div>`;
    document.getElementById('productConclusions').innerHTML = '';
  }

  window.CHARM = Object.assign(window.CHARM || {}, { renderProductHeader, renderHalalConclusion, resetProductSummary });
})();
