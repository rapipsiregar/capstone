/**
 * Sensereine Level 3 Three Trust Dimensions Paired Bar Chart & 7-Aspect Sub-Summary Renderer.
 * Pure semantic HTML/CSS visualization driven 100% by dynamic API data (<= 256 LOC).
 */
(function () {
  function renderProductDimensionsLoading() {
    const panel = document.getElementById('productDimensionsPanel');
    if (!panel) return;
    panel.innerHTML = `
      <div class="panel-head">
        <h2>Grafik Tiga Dimensi Kepercayaan</h2>
        <span class="muted">Memuat ringkasan dimensi komunikasi...</span>
      </div>
      <div class="state-box">Memuat proporsi kepercayaan tinggi dan keluhan per dimensi...</div>`;
  }

  function renderProductDimensionsError(errMessage, onRetry) {
    const panel = document.getElementById('productDimensionsPanel');
    if (!panel) return;
    const { esc } = window.Sensereine;
    panel.innerHTML = `
      <div class="panel-head">
        <h2>Grafik Tiga Dimensi Kepercayaan</h2>
      </div>
      <div class="state-box">
        <span>Gagal memuat grafik tiga dimensi (${esc(errMessage)}).</span>
        <button type="button" class="btn btn-outline" id="btnRetryDims">Coba Lagi</button>
      </div>`;
    document.getElementById('btnRetryDims')?.addEventListener('click', onRetry);
  }

  function renderDimensionColumn(dim) {
    const { esc, fmt, fmtPct } = window.Sensereine;
    const disc = Number(dim.discussed_count || 0);
    const isEmpty = Boolean(dim.is_empty) || disc === 0;
    const hiCnt = Number(dim.high_trust_count || 0);
    const loCnt = Number(dim.concern_count || 0);
    const undirected = Number(dim.undirected_count || 0);
    const hiPct = isEmpty ? 0 : Math.min(100, Math.max(0, Number(dim.high_trust_pct || 0)));
    const loPct = isEmpty ? 0 : Math.min(100, Math.max(0, Number(dim.concern_pct || 0)));
    const hiPx = Math.max(6, Math.round(hiPct * 0.74));
    const loPx = Math.max(6, Math.round(loPct * 0.74));
    const hiBarHtml = (!isEmpty && hiCnt > 0) ? `<div class="dim-bar dim-bar-hi" style="height:${hiPx}px" aria-hidden="true"></div>` : '';
    const loBarHtml = (!isEmpty && loCnt > 0) ? `<div class="dim-bar dim-bar-lo" style="height:${loPx}px" aria-hidden="true"></div>` : '';
    const metaText = isEmpty ? 'Belum dibahas (0 ulasan)' : `Dibahas pada ${fmt(disc)} ulasan pembeli${undirected > 0 ? `, ${fmt(undirected)} tanpa arah jelas` : ''}`;

    const aspectRows = (dim.aspects || []).map(a => {
      const aHi = Number(a.high_trust_count || 0);
      const aLo = Number(a.concern_count || 0);
      return `<tr>
        <th scope="row">${esc(a.name)}</th>
        <td><span class="aspect-pair"><span class="${aHi > 0 ? 'aspect-hi-num' : ''}">${fmt(aHi)}</span> positif</span> · <span class="aspect-pair"><span class="${aLo > 0 ? 'aspect-lo-num' : ''}">${fmt(aLo)}</span> ragu/keluhan</span></td>
      </tr>`;
    }).join('');

    return `
      <div class="dim-col">
        <div>
          <h3>${esc(dim.name)}</h3>
          <p class="dim-meta">${esc(metaText)}</p>
        </div>
        <div class="dim-col-body">
          <div class="dim-plot" role="group" aria-label="${esc(dim.name)}: ${fmt(hiCnt)} ulasan kepercayaan tinggi (${fmtPct(hiPct)}), ${fmt(loCnt)} ulasan ragu atau keluhan (${fmtPct(loPct)})">
            <div class="dim-bar-col">
              <div class="dim-stage">
                <div class="dim-bar-stat">
                  <strong>${fmt(hiCnt)} ulasan</strong>
                  <span>${fmtPct(hiPct)}</span>
                </div>
                ${hiBarHtml}
              </div>
              <span class="dim-bar-lbl">Kepercayaan tinggi</span>
            </div>
            <div class="dim-bar-col">
              <div class="dim-stage">
                <div class="dim-bar-stat">
                  <strong>${fmt(loCnt)} ulasan</strong>
                  <span>${fmtPct(loPct)}</span>
                </div>
                ${loBarHtml}
              </div>
              <span class="dim-bar-lbl">Ragu atau keluhan</span>
            </div>
          </div>
          <table class="aspect-table">
            <caption class="visually-hidden">Rincian aspek ${esc(dim.name)}</caption>
            <tbody>${aspectRows}</tbody>
          </table>
        </div>
      </div>`;
  }

  function renderProductDimensions(dimensions, totalReviews) {
    const panel = document.getElementById('productDimensionsPanel');
    if (!panel) return;
    const { esc, fmt } = window.Sensereine;
    if (!Array.isArray(dimensions) || !dimensions.length) {
      panel.innerHTML = `
        <div class="panel-head"><h2>Grafik Tiga Dimensi Kepercayaan</h2></div>
        <div class="state-box">Belum dibahas (0 ulasan) pada produk ini.</div>`;
      return;
    }

    panel.innerHTML = `
      <div class="panel-head">
        <div>
          <h2>Grafik Tiga Dimensi Kepercayaan</h2>
          <p class="muted">Aspek dikenali sistem pada ${fmt(totalReviews)} ulasan; arah positif atau keluhan dibaca dari kalimat pembeli</p>
        </div>
        <div class="dim-legend" aria-label="Keterangan batang grafik">
          <span class="dim-leg-item"><span class="dim-swatch dim-swatch-hi" aria-hidden="true"></span>Kepercayaan tinggi</span>
          <span class="dim-leg-item"><span class="dim-swatch dim-swatch-lo" aria-hidden="true"></span>Ragu atau keluhan</span>
        </div>
      </div>
      <div class="dim-grid">
        ${dimensions.map(d => renderDimensionColumn(d)).join('')}
      </div>`;
  }

  window.Sensereine = Object.assign(window.Sensereine || {}, {
    renderProductDimensionsLoading,
    renderProductDimensionsError,
    renderProductDimensions,
  });
})();
