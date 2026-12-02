/*
 * هسته روش تکراری گاوس–سایدل
 * دقیقاً مطابق الگوریتم جزوه:
 *   x_i^(k) = ( b_i - sum_{j<i} a_ij x_j^(k) - sum_{j>i} a_ij x_j^(k-1) ) / a_ii
 * توقف وقتی ||X^(k) - X^(k-1)|| <= eps
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.GaussSeidel = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var ZERO_TOLERANCE = 1e-14;

  function infinityNorm(v) {
    var max = 0;
    for (var i = 0; i < v.length; i++) {
      var a = Math.abs(v[i]);
      if (a > max) max = a;
    }
    return max;
  }

  function oneNorm(v) {
    var sum = 0;
    for (var i = 0; i < v.length; i++) sum += Math.abs(v[i]);
    return sum;
  }

  function twoNorm(v) {
    var sum = 0;
    for (var i = 0; i < v.length; i++) sum += v[i] * v[i];
    return Math.sqrt(sum);
  }

  function norm(v, type) {
    if (type === 'one') return oneNorm(v);
    if (type === 'two') return twoNorm(v);
    return infinityNorm(v);
  }

  /*
   * گام پیش‌نیاز: مرتب‌سازی سطرهای دستگاه.
   * سطرها طوری جابه‌جا می‌شوند که «تا حد امکان» بزرگ‌ترین ضریب هر سطر روی قطر
   * بیفتد. فقط سطرها جابه‌جا می‌شوند (نه ستون‌ها)، بنابراین ترتیب مجهول‌ها و
   * بردار جواب تغییری نمی‌کند.
   * خروجی: perm[newPos] = originalRow
   */
  function orderSystem(A, b) {
    var n = A.length;
    var rowOrder = [];
    var rowMax = [];

    for (var i = 0; i < n; i++) {
      var m = 0;
      for (var j = 0; j < n; j++) {
        var v = Math.abs(A[i][j]);
        if (v > m) m = v;
      }
      rowMax.push(m);
      rowOrder.push(i);
    }

    // سطرهای با بزرگ‌ترین ضریب اول انتخاب می‌شوند تا جای بهتری بگیرند
    rowOrder.sort(function (r1, r2) {
      return rowMax[r2] - rowMax[r1] || r1 - r2;
    });

    var used = new Array(n).fill(false);
    var perm = new Array(n).fill(-1); // perm[newPos] = originalRow

    for (var r = 0; r < n; r++) {
      var row = rowOrder[r];
      var bestCol = -1;
      var bestVal = -1;
      for (var c = 0; c < n; c++) {
        if (used[c]) continue;
        var val = Math.abs(A[row][c]);
        if (val > bestVal) {
          bestVal = val;
          bestCol = c;
        }
      }
      perm[bestCol] = row;
      used[bestCol] = true;
    }

    var orderedA = [];
    var orderedB = [];
    var changed = false;

    for (var pos = 0; pos < n; pos++) {
      var sourceRow = perm[pos];
      orderedA.push(A[sourceRow].slice());
      orderedB.push(b[sourceRow]);
      if (sourceRow !== pos) changed = true;
    }

    return { perm: perm, A: orderedA, b: orderedB, changed: changed };
  }

  // آیا ماتریس اکیداً قطری‌غالب است؟ (برای هشدار به کاربر؛ شرط همگرایی کافی)
  function isDiagonallyDominant(A) {
    var n = A.length;
    var rows = [];
    var all = true;
    for (var i = 0; i < n; i++) {
      var offDiagonal = 0;
      for (var j = 0; j < n; j++) {
        if (j !== i) offDiagonal += Math.abs(A[i][j]);
      }
      var ok = Math.abs(A[i][i]) > offDiagonal;
      rows.push(ok);
      if (!ok) all = false;
    }
    return { all: all, rows: rows };
  }

  /*
   * حل دستگاه A x = b با روش گاوس–سایدل.
   * خروجی شامل تمام گام‌ها و جزئیات محاسبه هر مؤلفه است تا در رابط کاربری
   * مرحله‌به‌مرحله نمایش داده شود.
   */
  function solve(A, b, initial, options) {
    options = options || {};
    var eps = options.eps != null ? options.eps : 1e-6;
    var maxIterations = options.maxIterations != null ? options.maxIterations : 100;
    var normType = options.normType || 'inf';

    // گام پیش‌نیاز جزوه: مرتب‌سازی سطرها پیش از شروع تکرارها
    var ordered = orderSystem(A, b);
    A = ordered.A;
    b = ordered.b;
    var n = b.length;

    var orderInfo = {
      perm: ordered.perm,
      A: ordered.A,
      b: ordered.b,
      changed: ordered.changed
    };

    var xOld = initial.slice(); // X^(k-1)
    var x = initial.slice();    // X^(k) — درجا به‌روزرسانی می‌شود

    var steps = [
      { k: 0, x: xOld.slice(), error: null, details: null, converged: false }
    ];

    for (var k = 1; k <= maxIterations; k++) {
      var details = [];

      for (var i = 0; i < n; i++) {
        if (Math.abs(A[i][i]) < ZERO_TOLERANCE) {
          return {
            status: 'zero-diagonal',
            zeroRow: i,
            zeroSourceRow: ordered.perm[i],
            order: orderInfo,
            steps: steps,
            iterations: k - 1,
            solution: null,
            error: null
          };
        }

        var sum = b[i];
        var terms = [];

        for (var j = 0; j < n; j++) {
          if (j === i) continue;
          var usesNewValue = j < i;               // x_j^(k) قبلاً محاسبه شده است
          var xj = usesNewValue ? x[j] : xOld[j]; // در غیر این صورت x_j^(k-1)
          sum -= A[i][j] * xj;
          terms.push({
            j: j,
            coefficient: A[i][j],
            value: xj,
            usesNewValue: usesNewValue
          });
        }

        x[i] = sum / A[i][i];

        details.push({
          i: i,
          b: b[i],
          diagonal: A[i][i],
          terms: terms,
          numerator: sum,
          value: x[i]
        });
      }

      var diff = [];
      for (var d = 0; d < n; d++) diff.push(x[d] - xOld[d]);
      var error = norm(diff, normType);
      var converged = error <= eps;

      steps.push({
        k: k,
        x: x.slice(),
        error: error,
        details: details,
        converged: converged
      });

      if (!isFinite(error)) {
        for (var q = 0; q < n; q++) {
          if (!isFinite(x[q])) {
            return {
              status: 'diverged',
              order: orderInfo,
              steps: steps,
              iterations: k,
              solution: null,
              error: error
            };
          }
        }
      }

      if (converged) {
        return {
          status: 'converged',
          order: orderInfo,
          steps: steps,
          iterations: k,
          solution: x.slice(),
          error: error
        };
      }

      for (var c = 0; c < n; c++) xOld[c] = x[c];
    }

    return {
      status: 'max-iterations',
      order: orderInfo,
      steps: steps,
      iterations: maxIterations,
      solution: x.slice(),
      error: steps[steps.length - 1].error
    };
  }

  // باقی‌مانده ‖b - Ax‖∞ برای اعتبارسنجی جواب نهایی
  function residual(A, b, x) {
    var n = b.length;
    var max = 0;
    for (var i = 0; i < n; i++) {
      var sum = b[i];
      for (var j = 0; j < n; j++) sum -= A[i][j] * x[j];
      var a = Math.abs(sum);
      if (a > max) max = a;
    }
    return max;
  }

  return {
    solve: solve,
    orderSystem: orderSystem,
    norm: norm,
    isDiagonallyDominant: isDiagonallyDominant,
    residual: residual
  };
});
