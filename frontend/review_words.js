/**
 * Sensereine Level 3 review card: words that decided the sentiment and each aspect, loaded when opened (<= 256 LOC).
 */
(function () {
  function reviewWordsHtml(reviewId) {
    return `<details class="word-details" data-review-id="${window.Sensereine.esc(reviewId)}">
      <summary>Kata penentu sentimen dan aspek</summary>
      <div class="word-body"></div>
    </details>`;
  }

  function wordSpans(words, cls, esc) {
    return words.length ? words.map(w => `<span class="${cls}">${esc(w)}</span>`).join(' ') : '<span class="muted">Tidak ada</span>';
  }

  function missingNote(missing) {
    const names = missing.map(t => (t === 'sentiment' ? 'sentimen' : 'aspek')).join(' dan ');
    return names ? `<p class="muted">Kata penentu ${names} belum tersedia untuk ulasan ini.</p>` : '';
  }

  function wordsTable(explanations, missing, esc) {
    if (!explanations.length && missing.length) return missingNote(missing);
    const rows = explanations.map(e => `<tr>
        <th scope="row">${e.target === 'sentiment' ? 'Sentimen' : 'Aspek'} ${esc(e.label)}</th>
        <td data-label="Mendukung">${wordSpans(e.strengthens, 'xai-high', esc)}</td>
        <td data-label="Melemahkan">${wordSpans(e.weakens, 'xai-low', esc)}</td>
      </tr>`).join('');
    const note = missing.length ? missingNote(missing) : explanations.some(e => e.target === 'aspect') ? '' : '<p class="muted">Tidak ada aspek yang terdeteksi pada ulasan ini.</p>';
    return `<table class="word-table">
        <caption class="visually-hidden">Kata yang mendukung dan melemahkan penilaian sistem</caption>
        <thead><tr><th scope="col">Penilaian sistem</th><th scope="col">Kata yang mendukung</th><th scope="col">Kata yang melemahkan</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>${note}`;
  }

  async function loadReviewWords(box) {
    const { esc, apiGet } = window.Sensereine;
    const body = box.querySelector('.word-body');
    box.dataset.state = 'loading';
    body.innerHTML = '<p class="muted">Memuat kata penentu...</p>';
    try {
      const data = await apiGet(`/review-words?review_id=${encodeURIComponent(box.dataset.reviewId)}`);
      body.innerHTML = wordsTable(data.explanations, data.missing || [], esc);
      box.dataset.state = 'ready';
    } catch (err) {
      box.dataset.state = '';
      body.innerHTML = `<p class="muted">Gagal memuat kata penentu (${esc(err.message)}).</p><button type="button" class="btn btn-outline">Coba Lagi</button>`;
      body.querySelector('button').addEventListener('click', () => loadReviewWords(box));
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    // toggle does not bubble, so the list listens during the capture phase
    document.getElementById('reviewList').addEventListener('toggle', e => {
      const box = e.target;
      if (box.matches('.word-details') && box.open && !box.dataset.state) loadReviewWords(box);
    }, true);
  });

  window.Sensereine = Object.assign(window.Sensereine || {}, { reviewWordsHtml });
})();
