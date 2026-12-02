(function () {
  'use strict';

  var MIN_N = 2;
  var MAX_N = 20;
  var MAX_ITER_LIMIT = 10000;

  // مثال عمداً با ترتیب سطرهای نامناسب وارد شده تا گام «مرتب‌سازی» دیده شود
  var SAMPLE = {
    n: 3,
    A: [
      ['-1', '4', '-1'],
      ['0', '-1', '4'],
      ['4', '-1', '0']
    ],
    b: ['4', '10', '2'],
    x0: ['0', '0', '0']
  };

  var NORM_SYMBOL = { inf: '∞', two: '2', one: '1' };

  var ICON_CHECK =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6L9 17l-5-5"/></svg>';
  var ICON_ALERT =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.3 4.2L2.7 17.4A2 2 0 004.4 20h15.2a2 2 0 001.7-2.6L13.7 4.2a2 2 0 00-3.4 0z"/><path d="M12 9v4M12 16.5v.5"/></svg>';
  var ICON_X =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/></svg>';

  var state = {
    n: 3,
    A: [],
    b: [],
    x0: [],
    result: null,
    lastRun: null,
    playing: false,
    playTimer: null
  };

  var els = {};

  /* ---------- helpers ---------- */

  function $(id) {
    return document.getElementById(id);
  }

  function escapeAttr(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/"/g, '&quot;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function parseNumber(raw) {
    if (raw === null || raw === undefined) return NaN;
    var s = String(raw).trim();
    if (s === '') return 0;

    s = s
      .replace(/[۰-۹]/g, function (ch) { return String('۰۱۲۳۴۵۶۷۸۹'.indexOf(ch)); })
      .replace(/[٠-٩]/g, function (ch) { return String('٠١٢٣٤٥٦٧٨٩'.indexOf(ch)); })
      .replace(/[−–—]/g, '-')
      .replace(/٫/g, '.')
      .replace(/\s+/g, '');

    var fraction = s.match(/^([+-]?\d+(?:\.\d+)?)\/([+-]?\d+(?:\.\d+)?)$/);
    if (fraction) {
      var numerator = Number(fraction[1]);
      var denominator = Number(fraction[2]);
      if (!isFinite(numerator) || !isFinite(denominator) || denominator === 0) return NaN;
      return numerator / denominator;
    }

    var value = Number(s);
    return Number.isFinite(value) ? value : NaN;
  }

  function fmt(value) {
    if (value === null || value === undefined) return '—';
    if (typeof value !== 'number' || Number.isNaN(value)) return 'NaN';
    if (!Number.isFinite(value)) return value > 0 ? '∞' : '−∞';
    if (value === 0) return '0';

    var abs = Math.abs(value);
    if (abs < 1e-4 || abs >= 1e7) {
      return value.toExponential(6).replace(/\.?0+e/, 'e');
    }
    return String(parseFloat(value.toFixed(10)));
  }

  // نمایش فشرده‌تر برای ماتریس مرتب‌شده (بدون از دست رفتن خوانایی)
  function fmtMatrix(value) {
    if (!isFinite(value)) return '—';
    if (value === 0) return '0';
    var abs = Math.abs(value);
    if (abs < 1e-4) return value.toExponential(2).replace(/\.?0+e/, 'e');
    return String(parseFloat(value.toFixed(6)));
  }

  function prefersReducedMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function smoothScroll(element, block) {
    if (!element || !element.scrollIntoView) return;
    element.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: block || 'nearest' });
  }

  function showError(message, focusEl) {
    els.formError.textContent = message;
    els.formError.hidden = false;
    if (focusEl) {
      focusEl.focus();
      smoothScroll(focusEl, 'center');
    }
  }

  function clearError() {
    els.formError.hidden = true;
    els.formError.textContent = '';
  }

  /* ---------- state ---------- */

  function loadSampleState() {
    state.n = SAMPLE.n;
    state.A = SAMPLE.A.map(function (row) { return row.slice(); });
    state.b = SAMPLE.b.slice();
    state.x0 = SAMPLE.x0.slice();
    state.result = null;
    state.lastRun = null;
  }

  function resizeState(n) {
    var A = [];
    var b = [];
    var x0 = [];

    for (var i = 0; i < n; i++) {
      var row = [];
      for (var j = 0; j < n; j++) {
        row.push(state.A[i] && state.A[i][j] !== undefined ? state.A[i][j] : '');
      }
      A.push(row);
      b.push(state.b[i] !== undefined ? state.b[i] : '');
      x0.push(state.x0[i] !== undefined ? state.x0[i] : '');
    }

    state.n = n;
    state.A = A;
    state.b = b;
    state.x0 = x0;
  }

  function readGrid() {
    var aInputs = els.matrixTable.querySelectorAll('input[data-kind="a"]');
    for (var i = 0; i < aInputs.length; i++) {
      state.A[Number(aInputs[i].dataset.row)][Number(aInputs[i].dataset.col)] = aInputs[i].value;
    }
    var bInputs = els.matrixTable.querySelectorAll('input[data-kind="b"]');
    for (var j = 0; j < bInputs.length; j++) {
      state.b[Number(bInputs[j].dataset.row)] = bInputs[j].value;
    }
    var xInputs = els.initialRow.querySelectorAll('input[data-kind="x0"]');
    for (var k = 0; k < xInputs.length; k++) {
      state.x0[Number(xInputs[k].dataset.row)] = xInputs[k].value;
    }
  }

  /* ---------- matrix grid ---------- */

  function buildMatrix() {
    var n = state.n;
    var html = '<thead><tr><th aria-hidden="true"></th>';

    for (var j = 0; j < n; j++) {
      html += '<th scope="col" dir="ltr">x<sub>' + (j + 1) + '</sub></th>';
    }
    html += '<th scope="col" class="b-col" dir="ltr">b</th></tr></thead><tbody>';

    for (var i = 0; i < n; i++) {
      html += '<tr><th scope="row">' + (i + 1) + '</th>';
      for (var c = 0; c < n; c++) {
        var diagonal = i === c ? ' diagonal' : '';
        html += '<td><input type="text" inputmode="decimal" autocomplete="off" spellcheck="false" dir="ltr"' +
          ' placeholder="0"' +
          ' class="matrix-input' + diagonal + '"' +
          ' data-kind="a" data-row="' + i + '" data-col="' + c + '"' +
          ' aria-label="ضریب معادله ' + (i + 1) + ' برای مجهول ' + (c + 1) + '"' +
          ' value="' + escapeAttr(state.A[i][c]) + '"></td>';
      }
      html += '<td class="b-col"><input type="text" inputmode="decimal" autocomplete="off" spellcheck="false" dir="ltr"' +
        ' placeholder="0" class="matrix-input b-input" data-kind="b" data-row="' + i + '"' +
        ' aria-label="سمت راست معادله ' + (i + 1) + '" value="' + escapeAttr(state.b[i]) + '"></td>';
      html += '</tr>';
    }

    html += '</tbody>';
    els.matrixTable.innerHTML = html;

    var compact = state.n >= 6;
    var dense = state.n >= 9;
    var micro = state.n >= 13;
    els.matrixTable.className = 'matrix' + (compact ? ' compact' : '') +
      (dense ? ' dense' : '') + (micro ? ' micro' : '');

    buildInitialRow();
    updateMatrixStatus();

    window.requestAnimationFrame(updateMatrixHint);
  }

  function buildInitialRow() {
    var html = '';
    for (var i = 0; i < state.n; i++) {
      html += '<label class="guess">' +
        '<span dir="ltr">x<sub>' + (i + 1) + '</sub><sup>(0)</sup></span>' +
        '<input type="text" inputmode="decimal" autocomplete="off" spellcheck="false" dir="ltr"' +
        ' placeholder="0" data-kind="x0" data-row="' + i + '"' +
        ' aria-label="تقریب اولیه مجهول ' + (i + 1) + '" value="' + escapeAttr(state.x0[i]) + '"></label>';
    }
    els.initialRow.innerHTML = html;
    els.initialRow.className = 'guess-row' + (state.n >= 6 ? ' compact' : '') +
      (state.n >= 9 ? ' dense' : '') + (state.n >= 13 ? ' micro' : '');
  }

  function updateMatrixHint() {
    if (!els.matrixHint || !els.matrixTable) return;
    var box = els.matrixTable.parentElement;
    if (!box) return;
    els.matrixHint.hidden = box.scrollWidth <= box.clientWidth + 1;
  }

  function setMatrixStatus(tone, text) {
    els.matrixStatus.className = 'matrix-status' + (tone ? ' ' + tone : '');
    els.matrixStatus.textContent = text;
  }

  function updateMatrixStatus() {
    var n = state.n;
    var invalidA = false;
    var invalidB = false;
    var A = [];

    for (var i = 0; i < n; i++) {
      A.push([]);
      for (var j = 0; j < n; j++) {
        var v = parseNumber(state.A[i][j]);
        if (Number.isNaN(v)) invalidA = true;
        A[i].push(v);
      }
    }

    var bNum = [];
    for (var k = 0; k < n; k++) {
      var bv = parseNumber(state.b[k]);
      if (Number.isNaN(bv)) invalidB = true;
      bNum.push(bv);
    }

    if (invalidA) {
      setMatrixStatus('bad', 'برخی مقادیر ماتریس عددی نیستند.');
      return;
    }
    if (invalidB) {
      setMatrixStatus('bad', 'برخی مقادیر بردار b عددی نیستند.');
      return;
    }

    var order = GaussSeidel.orderSystem(A, bNum);
    var originalZero = false;
    for (var z = 0; z < n; z++) {
      if (Math.abs(A[z][z]) < 1e-14) originalZero = true;
    }

    for (var r = 0; r < n; r++) {
      if (Math.abs(order.A[r][r]) < 1e-14) {
        var origRow = order.perm[r] + 1;
        var zeroText = order.changed
          ? 'پس از مرتب‌سازی، سطر ' + origRow + ' در جایگاه ' + (r + 1) + ' قطری صفر دارد؛ روش قابل اجرا نیست.'
          : 'عنصر قطری سطر ' + (r + 1) + ' صفر است؛ روش قابل اجرا نیست.';
        setMatrixStatus('bad', zeroText);
        return;
      }
    }

    var lead = '';
    if (order.changed) {
      lead = originalZero
        ? 'قطر اصلی صفر بود و با مرتب‌سازی سطرها اصلاح شد؛ '
        : 'سطرها مرتب شدند؛ ';
    }

    var dominance = GaussSeidel.isDiagonallyDominant(order.A);
    if (dominance.all) {
      setMatrixStatus('ok', lead + 'همهٔ سطرها اکیداً قطری‌غالب‌اند؛ همگرایی روش تضمین می‌شود.');
      return;
    }

    var badRows = [];
    for (var q = 0; q < dominance.rows.length; q++) {
      if (!dominance.rows[q]) badRows.push(order.perm[q] + 1);
    }

    var text = badRows.length === 1
      ? 'سطر ' + badRows[0] + ' اکیداً قطری‌غالب نیست؛'
      : 'سطرهای ' + badRows.join('، ') + ' اکیداً قطری‌غالب نیستند؛';
    setMatrixStatus('warn', lead + text + ' همگرایی تضمین نمی‌شود.');
  }

  function changeSize(requested) {
    var n = Math.round(Number(requested));
    if (!isFinite(n)) n = state.n;
    n = Math.max(MIN_N, Math.min(MAX_N, n));

    if (n === state.n) {
      els.sizeInput.value = String(state.n);
      return;
    }

    readGrid();
    resizeState(n);
    els.sizeInput.value = String(n);
    clearError();
    buildMatrix();
    resetResults();
  }

  /* ---------- results ---------- */

  function markStale() {
    if (state.playing) stopPlayback();
    if (state.result && !els.results.hidden) {
      els.staleNote.hidden = false;
    }
  }

  function resetResults() {
    stopPlayback();
    state.result = null;
    state.lastRun = null;
    els.results.hidden = true;
    els.emptyState.hidden = false;
    els.playBtn.hidden = true;
    els.playBtn.textContent = 'مرور گام‌به‌گام';
    els.staleNote.hidden = true;
    if (els.orderCard) {
      els.orderCard.hidden = true;
      els.orderCard.innerHTML = '';
    }
    els.statusBanner.className = 'status-banner';
    els.statusBanner.innerHTML = '';
    els.stats.innerHTML = '';
    els.solutionCard.hidden = true;
    els.solutionCard.innerHTML = '';
    els.stepsTable.innerHTML = '';
  }

  function getStatusInfo(result, run) {
    var symbol = NORM_SYMBOL[run.normType] || '∞';
    var kk = result.iterations;
    var mathNorm = '<span dir="ltr" class="math-inline">‖X<sup>(' + kk + ')</sup> − X<sup>(' + (kk - 1) + ')</sup>‖<sub>' +
      symbol + '</sub> ≤ ε</span>';

    if (result.status === 'converged') {
      return {
        tone: 'success',
        title: 'همگرا شد',
        message: 'پس از ' + result.iterations + ' تکرار، شرط ' + mathNorm + ' برقرار شد.',
        icon: ICON_CHECK
      };
    }

    if (result.status === 'max-iterations') {
      return {
        tone: 'warning',
        title: 'به معیار دقت نرسید',
        message: 'در ' + result.iterations + ' تکرار شرط ' + mathNorm +
          ' برقرار نشد. ممکن است ماتریس قطری‌غالب نباشد یا حداکثر تکرار کافی نباشد.',
        icon: ICON_ALERT
      };
    }

    if (result.status === 'diverged') {
      return {
        tone: 'danger',
        title: 'واگرا شد',
        message: 'مقادیر در حین اجرا به بی‌نهایت میل کردند. ماتریس را قطری‌غالب کنید یا تقریب اولیه را تغییر دهید.',
        icon: ICON_X
      };
    }

    var row = (result.zeroRow != null ? result.zeroRow : 0) + 1;
    return {
      tone: 'danger',
      title: 'قابل اجرا نیست',
      message: 'عنصر قطری سطر ' + row + ' صفر است؛ تقسیم در فرمول ممکن نیست.',
      icon: ICON_X
    };
  }

  function renderSolution(result, run) {
    var solution = result.solution;
    var valid = Array.isArray(solution) && solution.every(function (v) { return isFinite(v); });

    if (!valid) {
      els.solutionCard.hidden = true;
      els.solutionCard.innerHTML = '';
      return;
    }

    var chips = solution.map(function (value, index) {
      return '<span class="sol-chip">x<sub>' + (index + 1) + '</sub> = <b>' + fmt(value) + '</b></span>';
    }).join('');

    var converged = result.status === 'converged';
    var tag = converged
      ? '<span class="solution-tag">همگرا</span>'
      : '<span class="solution-tag muted">نرسیده به ε</span>';
    var residualValue = GaussSeidel.residual(run.A, run.b, solution);

    els.solutionCard.innerHTML =
      '<div class="solution-head"><h3>' + (converged ? 'جواب تقریبی' : 'آخرین تقریب') + '</h3>' + tag + '</div>' +
      '<div class="solution-vector">' + chips + '</div>' +
      '<p class="residual">باقی‌مانده <span dir="ltr" class="math-inline">‖b − Ax‖<sub>∞</sub></span>:' +
      ' <code dir="ltr">' + fmt(residualValue) + '</code></p>';
    els.solutionCard.hidden = false;
  }

  function renderOrder(order) {
    if (!els.orderCard) return;
    if (!order || !order.A || !order.A.length) {
      els.orderCard.hidden = true;
      els.orderCard.innerHTML = '';
      return;
    }

    var n = order.A.length;
    var head = '<thead><tr><th scope="col" class="row-origin">سطر اصلی</th>';
    for (var j = 0; j < n; j++) {
      head += '<th scope="col" dir="ltr">x<sub>' + (j + 1) + '</sub></th>';
    }
    head += '<th scope="col" class="b-col" dir="ltr">b</th></tr></thead>';

    var body = '<tbody>';
    for (var i = 0; i < n; i++) {
      var sourceRow = order.perm[i];
      body += '<tr><th scope="row" class="row-origin" title="سطر ' + (sourceRow + 1) + ' از ورودی اصلی">' +
        (sourceRow + 1) + '</th>';
      for (var c = 0; c < n; c++) {
        body += '<td' + (i === c ? ' class="diagonal"' : '') + '>' + fmtMatrix(order.A[i][c]) + '</td>';
      }
      body += '<td class="b-col">' + fmtMatrix(order.b[i]) + '</td></tr>';
    }
    body += '</tbody>';

    var badge = order.changed
      ? '<span class="order-badge changed">مرتب شد</span>'
      : '<span class="order-badge same">بدون تغییر</span>';

    var permText = order.perm.map(function (r) { return r + 1; }).join(' → ');
    var note = order.changed
      ? 'سطرها طوری جابه‌جا شدند که بزرگ‌ترین ضریب هر سطر روی قطر قرار گیرد.' +
        '<span class="perm-line">ترتیب جدید سطرهای اصلی: <span dir="ltr" class="mono">' + permText + '</span></span>'
      : 'دستگاه از قبل مرتب است؛ بزرگ‌ترین ضریب هر سطر روی قطر قرار دارد.';

    els.orderCard.innerHTML =
      '<div class="order-head">' +
        '<div class="order-titles"><h3>مرتب‌سازی دستگاه</h3>' +
        '<p class="order-note">پیش از شروع تکرارها، ' + note + '</p></div>' + badge +
      '</div>' +
      '<div class="order-scroll"><table class="ordered-table' + (n >= 6 ? ' compact' : '') + '" dir="ltr">' +
        head + body + '</table></div>';

    els.orderCard.hidden = false;
  }

  function renderTable(result, run) {
    var n = run.n;
    var symbol = NORM_SYMBOL[run.normType] || '∞';
    var head = '<thead><tr><th scope="col" class="step-num">تکرار</th>';

    for (var j = 0; j < n; j++) {
      head += '<th scope="col" dir="ltr">x<sub>' + (j + 1) + '</sub></th>';
    }
    head += '<th scope="col" class="err-col">خطا<span class="th-sub">نرم ' + symbol + '</span></th></tr></thead>';

    var body = '<tbody>';
    for (var s = 0; s < result.steps.length; s++) {
      var step = result.steps[s];
      var cells = '';

      for (var v = 0; v < step.x.length; v++) {
        cells += '<td>' + fmt(step.x[v]) + '</td>';
      }

      var errorCell = step.error === null
        ? '<td class="err-cell">—</td>'
        : '<td class="err-cell">' + fmt(step.error) + '</td>';
      var rowClass = 'step-row' + (step.converged ? ' final-row' : '');

      body += '<tr class="' + rowClass + '" data-k="' + step.k + '" tabindex="0" aria-expanded="false">' +
        '<td class="step-num"><span class="chev" aria-hidden="true">▾</span>' + step.k + '</td>' +
        cells + errorCell + '</tr>' +
        '<tr class="step-detail" data-k="' + step.k + '" hidden>' +
        '<td colspan="' + (n + 2) + '"><div class="detail-box"></div></td></tr>';
    }
    body += '</tbody>';

    els.stepsTable.className = 'steps-table' + (n >= 5 ? ' compact' : '');
    els.stepsTable.innerHTML = head + body;
    els.stepsTable.style.minWidth = (n * 96 + 146) + 'px';

    var scrollBox = els.stepsTable.parentElement;
    scrollBox.classList.toggle('all-rows', result.steps.length <= 14);

    if (els.tableHint) {
      window.requestAnimationFrame(function () {
        var base = 'برای دیدن جزئیات محاسبهٔ هر تکرار، روی سطر آن کلیک کنید.';
        var scrolls = scrollBox.scrollWidth > scrollBox.clientWidth + 1;
        els.tableHint.textContent = base + (scrolls
          ? ' برای دیدن همهٔ ستون‌ها، جدول را افقی بکشید؛ ستون تکرار ثابت می‌ماند.'
          : '');
      });
    }
  }

  function renderResults(result, run) {
    var info = getStatusInfo(result, run);

    els.emptyState.hidden = true;
    els.results.hidden = false;
    els.staleNote.hidden = true;
    renderOrder(result.order);
    els.playBtn.hidden = false;
    els.playBtn.disabled = false;
    els.playBtn.textContent = 'مرور گام‌به‌گام';

    els.statusBanner.className = 'status-banner ' + info.tone;
    els.statusBanner.innerHTML =
      '<div class="status-icon">' + info.icon + '</div>' +
      '<div><strong>' + info.title + '</strong><p>' + info.message + '</p></div>';

    els.stats.innerHTML =
      '<div class="stat"><span>تعداد تکرار</span><strong>' + result.iterations + '</strong></div>' +
      '<div class="stat"><span>خطای نهایی</span><strong>' + fmt(result.error) + '</strong></div>' +
      '<div class="stat"><span>معیار دقت ε</span><strong>' + fmt(run.eps) + '</strong></div>';

    renderSolution(result, run);
    renderTable(result, run);
  }

  /* ---------- iteration details ---------- */

  function buildDetail(step, run) {
    var symbol = NORM_SYMBOL[run.normType] || '∞';

    if (step.k === 0) {
      var chips = step.x.map(function (value, index) {
        return '<span class="detail-chip" dir="ltr">x<sub>' + (index + 1) + '</sub> = ' + fmt(value) + '</span>';
      }).join('');

      return '<div class="detail-top"><strong>تقریب اولیه</strong>' +
        '<span class="detail-badge muted-badge">شروع الگوریتم</span></div>' +
        '<div class="detail-vector">' + chips + '</div>' +
        '<p class="detail-note">الگوریتم از این مقادیر به‌عنوان <span dir="ltr">X<sup>(0)</sup></span> شروع می‌کند.</p>';
    }

    var kk = step.k;
    var prevK = kk - 1;
    var order = state.result && state.result.order;

    var components = step.details.map(function (detail) {
      var sourceRow = order && order.perm ? order.perm[detail.i] : detail.i;
      var rowTag = sourceRow !== detail.i
        ? ' <span class="orig-row">(سطر اصلی ' + (sourceRow + 1) + ')</span>'
        : '';

      var terms = detail.terms.map(function (term) {
        if (term.coefficient === 0) return '';
        var cls = term.usesNewValue ? 'src-new' : 'src-old';
        var hint = term.usesNewValue ? 'مقدار به‌روزشده در همین تکرار' : 'مقدار تکرار قبل';
        return ' <span class="formula-term">− (' + fmt(term.coefficient) + ')·<span class="term-chip ' + cls + '" title="' + hint + '">' +
          'x<sub>' + (term.j + 1) + '</sub>=' + fmt(term.value) + '</span></span>';
      }).join('');

      return '<div class="calc">' +
        '<div class="calc-head"><span>از معادله ' + (detail.i + 1) + rowTag + '</span>' +
        '<span class="calc-eq" dir="ltr">x<sub>' + (detail.i + 1) + '</sub><sup>(' + kk + ')</sup></span></div>' +
        '<div class="calc-formula" dir="ltr">x<sub>' + (detail.i + 1) + '</sub><sup>(' + kk + ')</sup> = ( ' +
        fmt(detail.b) + terms + ' )' +
        '<span class="formula-result"> / ' + fmt(detail.diagonal) +
        ' = <span class="result">' + fmt(detail.value) + '</span></span></div>' +
        '</div>';
    }).join('');

    var badge = step.converged ? '<span class="detail-badge">به معیار دقت رسید</span>' : '';
    var errorText = 'خطای این تکرار (نرم ' + symbol + '): <span class="mono">' + fmt(step.error) + '</span>';
    var wide = step.x.length >= 7;

    return '<div class="detail-top"><strong>جزئیات تکرار ' + kk + '</strong>' + badge + '</div>' +
      '<div class="legend">' +
      '<span><i class="dot new"></i> مقدار جدید <span dir="ltr">X<sup>(' + kk + ')</sup></span></span>' +
      '<span><i class="dot old"></i> مقدار قبلی <span dir="ltr">X<sup>(' + prevK + ')</sup></span></span>' +
      '<span class="legend-err">' + errorText + ' • ε = <span class="mono">' + fmt(run.eps) + '</span></span>' +
      '</div>' +
      '<div class="calc-grid' + (wide ? ' two' : '') + '">' + components + '</div>';
  }

  function setRowOpen(row, open) {
    var detailRow = row.nextElementSibling;
    if (!detailRow || !detailRow.classList.contains('step-detail')) return;

    row.classList.toggle('open', open);
    row.setAttribute('aria-expanded', open ? 'true' : 'false');

    var box = detailRow.querySelector('.detail-box');
    if (open) {
      if (!box.dataset.built) {
        box.innerHTML = buildDetail(state.result.steps[Number(row.dataset.k)], state.lastRun);
        box.dataset.built = '1';
      }
      detailRow.hidden = false;
    } else {
      detailRow.hidden = true;
    }
  }

  function toggleRow(row) {
    setRowOpen(row, !row.classList.contains('open'));
  }

  function closeAllRows() {
    var rows = els.stepsTable.querySelectorAll('.step-row.open');
    for (var i = 0; i < rows.length; i++) setRowOpen(rows[i], false);
  }

  /* ---------- playback ---------- */

  function startPlayback() {
    stopPlayback();
    state.playing = true;
    els.playBtn.textContent = 'توقف مرور';
    closeAllRows();

    var rows = els.stepsTable.querySelectorAll('.step-row');
    var index = 0;

    function tick() {
      if (!state.playing) return;
      if (index >= rows.length) {
        finishPlayback();
        return;
      }

      var active = els.stepsTable.querySelectorAll('.step-row.active');
      for (var a = 0; a < active.length; a++) active[a].classList.remove('active');

      var row = rows[index];
      setRowOpen(row, true);
      row.classList.add('active');
      smoothScroll(row, 'center');
      index++;

      state.playTimer = window.setTimeout(tick, index < rows.length ? 950 : 1300);
    }

    tick();
  }

  function finishPlayback() {
    state.playing = false;
    state.playTimer = null;
    els.playBtn.textContent = 'مرور گام‌به‌گام';
  }

  function stopPlayback() {
    if (state.playTimer) {
      clearTimeout(state.playTimer);
      state.playTimer = null;
    }
    if (state.playing) {
      state.playing = false;
      els.playBtn.textContent = 'مرور گام‌به‌گام';
    }
    var active = els.stepsTable.querySelectorAll('.step-row.active');
    for (var i = 0; i < active.length; i++) active[i].classList.remove('active');
  }

  /* ---------- actions ---------- */

  function clearInvalidMarks() {
    var marks = document.querySelectorAll('.invalid');
    for (var i = 0; i < marks.length; i++) marks[i].classList.remove('invalid');
  }

  function handleSolve() {
    clearError();
    if (state.playing) stopPlayback();
    readGrid();
    clearInvalidMarks();

    var n = state.n;
    var invalidInputs = [];
    var A = [];
    var b = new Array(n).fill(0);
    var x0 = new Array(n).fill(0);
    var i;
    var j;

    for (i = 0; i < n; i++) A.push(new Array(n).fill(0));

    var aInputs = els.matrixTable.querySelectorAll('input[data-kind="a"]');
    for (i = 0; i < aInputs.length; i++) {
      var aInput = aInputs[i];
      var aValue = parseNumber(aInput.value);
      if (Number.isNaN(aValue)) {
        aInput.classList.add('invalid');
        invalidInputs.push(aInput);
      } else {
        A[Number(aInput.dataset.row)][Number(aInput.dataset.col)] = aValue;
      }
    }

    var bInputs = els.matrixTable.querySelectorAll('input[data-kind="b"]');
    for (i = 0; i < bInputs.length; i++) {
      var bInput = bInputs[i];
      var bValue = parseNumber(bInput.value);
      if (Number.isNaN(bValue)) {
        bInput.classList.add('invalid');
        invalidInputs.push(bInput);
      } else {
        b[Number(bInput.dataset.row)] = bValue;
      }
    }

    var xInputs = els.initialRow.querySelectorAll('input[data-kind="x0"]');
    for (i = 0; i < xInputs.length; i++) {
      var xInput = xInputs[i];
      var xValue = parseNumber(xInput.value);
      if (Number.isNaN(xValue)) {
        xInput.classList.add('invalid');
        invalidInputs.push(xInput);
      } else {
        x0[Number(xInput.dataset.row)] = xValue;
      }
    }

    if (invalidInputs.length > 0) {
      showError('مقادیر واردشده معتبر نیستند؛ خانه‌های قرمزرنگ را اصلاح کنید.', invalidInputs[0]);
      return;
    }

    var eps = parseNumber(els.epsInput.value);
    if (!(eps > 0)) {
      els.epsInput.classList.add('invalid');
      showError('معیار دقت ε باید عددی بزرگ‌تر از صفر باشد.', els.epsInput);
      return;
    }

    var maxIterations = parseNumber(els.maxIterInput.value);
    if (!Number.isInteger(maxIterations) || maxIterations < 1 || maxIterations > MAX_ITER_LIMIT) {
      els.maxIterInput.classList.add('invalid');
      showError('حداکثر تکرار باید عددی صحیح بین 1 تا ' + MAX_ITER_LIMIT + ' باشد.', els.maxIterInput);
      return;
    }

    // پس از مرتب‌سازی سطرها، درایه‌های قطری باید ناصفر باشند
    var ordering = GaussSeidel.orderSystem(A, b);
    for (i = 0; i < n; i++) {
      if (Math.abs(ordering.A[i][i]) < 1e-14) {
        var sourceRow = ordering.perm[i];
        var cellInput = els.matrixTable.querySelector(
          'input[data-kind="a"][data-row="' + sourceRow + '"][data-col="' + i + '"]'
        );
        if (cellInput) cellInput.classList.add('invalid');
        var msg = ordering.changed
          ? 'پس از مرتب‌سازی، درایهٔ سطر ' + (sourceRow + 1) + ' و ستون ' + (i + 1) + ' روی قطر صفر است؛ روش قابل اجرا نیست.'
          : 'عنصر قطری سطر ' + (i + 1) + ' صفر است؛ پیش از اجرا آن را اصلاح کنید.';
        showError(msg, cellInput);
        return;
      }
    }

    var normType = els.normSelect.value;
    var result = GaussSeidel.solve(A, b, x0, {
      eps: eps,
      maxIterations: maxIterations,
      normType: normType
    });

    state.result = result;
    state.lastRun = {
      n: n,
      A: A,
      b: b,
      x0: x0,
      eps: eps,
      maxIterations: maxIterations,
      normType: normType
    };

    renderResults(result, state.lastRun);

    if (window.matchMedia && window.matchMedia('(max-width: 1020px)').matches) {
      window.requestAnimationFrame(function () {
        smoothScroll(els.outputPanel, 'start');
      });
    }
  }

  function loadSample() {
    loadSampleState();
    els.sizeInput.value = String(SAMPLE.n);
    els.epsInput.value = '1e-6';
    els.maxIterInput.value = '100';
    els.normSelect.value = 'inf';
    clearInvalidMarks();
    clearError();
    buildMatrix();
    resetResults();
  }

  function clearAll() {
    readGrid();
    var n = state.n;
    state.A = [];
    state.b = [];
    state.x0 = [];

    for (var i = 0; i < n; i++) {
      var row = [];
      for (var j = 0; j < n; j++) row.push('');
      state.A.push(row);
      state.b.push('');
      state.x0.push('');
    }

    clearInvalidMarks();
    clearError();
    buildMatrix();
    resetResults();

    var firstInput = els.matrixTable.querySelector('input');
    if (firstInput) firstInput.focus();
  }

  /* ---------- events ---------- */

  function bindEvents() {
    els.sizeMinus.addEventListener('click', function () { changeSize(state.n - 1); });
    els.sizePlus.addEventListener('click', function () { changeSize(state.n + 1); });
    els.sizeInput.addEventListener('change', function () {
      var value = parseInt(els.sizeInput.value, 10);
      changeSize(isFinite(value) ? value : state.n);
    });

    els.matrixTable.addEventListener('input', function (event) {
      var input = event.target;
      if (!input || input.tagName !== 'INPUT') return;
      var kind = input.dataset.kind;
      var row = Number(input.dataset.row);

      if (kind === 'a') {
        state.A[row][Number(input.dataset.col)] = input.value;
      } else if (kind === 'b') {
        state.b[row] = input.value;
      }

      input.classList.remove('invalid');
      updateMatrixStatus();
      markStale();
    });

    els.initialRow.addEventListener('input', function (event) {
      var input = event.target;
      if (!input || input.tagName !== 'INPUT') return;
      state.x0[Number(input.dataset.row)] = input.value;
      input.classList.remove('invalid');
      markStale();
    });

    els.epsInput.addEventListener('input', function () {
      els.epsInput.classList.remove('invalid');
      markStale();
    });

    els.maxIterInput.addEventListener('input', function () {
      els.maxIterInput.classList.remove('invalid');
      markStale();
    });

    els.normSelect.addEventListener('change', markStale);
    els.solveBtn.addEventListener('click', handleSolve);
    els.sampleBtn.addEventListener('click', loadSample);
    els.clearBtn.addEventListener('click', clearAll);
    els.playBtn.addEventListener('click', function () {
      if (state.playing) {
        stopPlayback();
      } else if (state.result) {
        startPlayback();
      }
    });

    els.stepsTable.addEventListener('click', function (event) {
      var row = event.target.closest ? event.target.closest('tr.step-row') : null;
      if (!row) return;
      if (state.playing) stopPlayback();
      toggleRow(row);
    });

    els.stepsTable.addEventListener('keydown', function (event) {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      var row = event.target.closest ? event.target.closest('tr.step-row') : null;
      if (!row) return;
      event.preventDefault();
      if (state.playing) stopPlayback();
      toggleRow(row);
    });

    window.addEventListener('resize', function () {
      window.requestAnimationFrame(updateMatrixHint);
    });
  }

  /* ---------- init ---------- */

  function init() {
    els.sizeInput = $('sizeInput');
    els.sizeMinus = $('sizeMinus');
    els.sizePlus = $('sizePlus');
    els.normSelect = $('normSelect');
    els.matrixTable = $('matrixTable');
    els.matrixStatus = $('matrixStatus');
    els.matrixHint = $('matrixHint');
    els.initialRow = $('initialRow');
    els.epsInput = $('epsInput');
    els.maxIterInput = $('maxIterInput');
    els.solveBtn = $('solveBtn');
    els.sampleBtn = $('sampleBtn');
    els.clearBtn = $('clearBtn');
    els.formError = $('formError');
    els.outputPanel = $('outputPanel');
    els.emptyState = $('emptyState');
    els.results = $('results');
    els.staleNote = $('staleNote');
    els.statusBanner = $('statusBanner');
    els.stats = $('stats');
    els.solutionCard = $('solutionCard');
    els.stepsTable = $('stepsTable');
    els.tableHint = $('tableHint');
    els.orderCard = $('orderCard');
    els.playBtn = $('playBtn');

    loadSampleState();
    els.sizeInput.value = String(state.n);
    els.epsInput.value = '1e-6';
    els.maxIterInput.value = '100';
    els.normSelect.value = 'inf';

    buildMatrix();
    bindEvents();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
