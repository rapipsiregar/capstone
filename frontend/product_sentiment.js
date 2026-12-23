/**
 * Sensereine Level 3 sentiment proportions, most discussed aspect, and system certainty on review cards (<= 256 LOC).
 */
(function () {
  const DOTS = { Positif: 'dot-hi', Netral: 'dot-md', Negatif: 'dot-lo' };

  function aspectSentence(aspect, total) {
    const { esc, fmt, fmtPct } = window.Sensereine;
    if (!aspect) return 'Belum ada aspek yang dikenali pada ulasan produk ini.';
    const others = aspect.others.map(o => `${esc(o.name)} (${fmt(o.count)} ulasan)`).join(' dan ');
    return `${esc(aspect.name)}, dibahas pada ${fmt(aspect.count)} dari ${fmt(total)} ulasan (${fmtPct(aspect.pct)}).${others ? ` Berikutnya ${others}.` : ''}`;
  }

  function sentimentPanelHtml(info) {
    const { esc, fmt, fmtPct } = window.Sensereine;
    const cells = Object.entries(info.sentiment_counts || {}).map(([name, count]) => `
          <div class="stat-cell">
            <span class="stat-lbl"><span class="dot ${DOTS[name] || ''}"></span>${esc(name)}</span>
            <strong class="stat-val">${fmtPct(info.sentiment_pct[name])}</strong>
            <span class="stat-sub">${fmt(count)} ulasan</span>
          </div>`).join('');
    const note = info.sentiment_analyzed
      ? 'Sentimen menunjukkan nada ulasan. Ulasan netral paling sering terbaca sebagai positif, jadi anggap angka ini perkiraan.'
      : 'Sentimen ulasan produk ini belum dianalisis sistem.';
    return `<article class="panel" id="sentimentPanel">
        <div class="panel-head">
          <h2>Sentimen &amp; Aspek yang Paling Dibahas</h2>
          <span class="muted">Dari ${fmt(info.sentiment_analyzed)} ulasan yang dianalisis</span>
        </div>
        <div class="halal-body">
          <div class="stat-strip-3">${cells}</div>
          <div class="summary-stack">
            <p><b>Aspek paling dibahas:</b> ${aspectSentence(info.dominant_aspect, info.total_reviews)}</p>
            <p><b>Cara membaca:</b> ${note}</p>
          </div>
        </div>
      </article>`;
  }

  function certaintyHtml(r) {
    const { esc, fmtPct } = window.Sensereine;
    const part = (label, score) => (label && score !== null && score !== undefined ? `${fmtPct(score * 100)} untuk ${esc(label)}` : '');
    const parts = [part(r.trust_label, r.confidence), part(r.sentiment_label && `sentimen ${r.sentiment_label}`, r.sentiment_confidence)].filter(Boolean);
    return parts.length ? `<p class="review-certainty">Keyakinan sistem: ${parts.join(', ')}</p>` : '';
  }

  window.Sensereine = Object.assign(window.Sensereine || {}, { sentimentPanelHtml, certaintyHtml });
})();
