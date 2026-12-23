/**
 * Sensereine Level 3 review period filter: year choices from the API and the empty period state (<= 256 LOC).
 */
(function () {
  function setPeriodQuery(qs, year) {
    if (!year) return;
    qs.set('start_date', `${year}-01-01`);
    qs.set('end_date', `${year}-12-31`);
  }

  function fillPeriodOptions(years, selected) {
    const { esc } = window.Sensereine;
    const sel = document.getElementById('selPeriod');
    sel.innerHTML = '<option value="">Semua periode</option>' + years.map(y => `<option value="${esc(y)}">Tahun ${esc(y)}</option>`).join('');
    sel.value = selected;
  }

  function renderEmptyPeriod(info, year, onReset) {
    const { esc } = window.Sensereine;
    window.Sensereine.resetProductSummary(info.product_name);
    document.getElementById('productHeader').insertAdjacentHTML('beforeend', `
      <div class="state-box" id="emptyPeriod">
        <span>Belum ada ulasan ${esc(info.product_name)} pada tahun ${esc(year)}, jadi tidak ada ringkasan yang bisa ditampilkan.</span>
        <button type="button" class="btn btn-outline" id="btnAllPeriods">Tampilkan Semua Periode</button>
      </div>`);
    document.getElementById('btnAllPeriods').addEventListener('click', onReset);
    document.getElementById('productDimensionsPanel').hidden = true;
  }

  window.Sensereine = Object.assign(window.Sensereine || {}, { setPeriodQuery, fillPeriodOptions, renderEmptyPeriod });
})();
