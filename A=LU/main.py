from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from fractions import Fraction
import io
import math
import random
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.widgets import Button

# غیرفعال کردن میانبرهای پیش‌فرض مزاحم Matplotlib جهت جلوگیری از تداخل با ویرایش سلول‌ها
for _keymap in ("keymap.back", "keymap.forward", "keymap.home", "keymap.save", "keymap.fullscreen"):
    if _keymap in mpl.rcParams:
        mpl.rcParams[_keymap] = []

# مقدار عددی دقیق (Fraction) یا مقادیر حدی (inf, -inf, nan) هنگام تقسیم بر صفر
ExtVal = Fraction | float
MatrixE = list[list[ExtVal | None]]


# =============================================================================
# ۱. لایه حساب گویای توسعه‌یافته (پشتیبانی ایمن از Fraction، بی‌نهایت و NaN)
# =============================================================================

def is_finite_val(v: ExtVal | None) -> bool:
    """بررسی متناهی و گویا بودن مقدار (یعنی Fraction معتبر)."""
    return isinstance(v, Fraction)


def is_zero_val(v: ExtVal | None) -> bool:
    """بررسی صفر بودن مقدار (چه Fraction و چه float)."""
    return (isinstance(v, Fraction) and v == 0) or (isinstance(v, float) and v == 0.0)


def is_inf_val(v: ExtVal | None) -> bool:
    """بررسی بی‌نهایت بودن مقدار (+inf یا -inf)."""
    return isinstance(v, float) and math.isinf(v)


def is_nan_val(v: ExtVal | None) -> bool:
    """بررسی مبهم بودن مقدار (مانند 0/0 یا inf - inf)."""
    return isinstance(v, float) and math.isnan(v)


def ext_add(a: ExtVal, b: ExtVal) -> ExtVal:
    """جمع دقیق دو عدد با پشتیبانی از بی‌نهایت و NaN."""
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a + b
    return float(a) + float(b)


def ext_sub(a: ExtVal, b: ExtVal) -> ExtVal:
    """تفریق دقیق دو عدد با پشتیبانی از بی‌نهایت و NaN."""
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a - b
    return float(a) - float(b)


def ext_mul(a: ExtVal, b: ExtVal) -> ExtVal:
    """ضرب دقیق دو عدد با پشتیبانی از بی‌نهایت و NaN."""
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a * b
    return float(a) * float(b)


def ext_div(a: ExtVal, b: ExtVal) -> ExtVal:
    """تقسیم دقیق دو عدد؛ در صورت صفر بودن مخرج، ±inf (یا NaN برای 0/0) برمی‌گرداند."""
    if is_zero_val(b):
        if is_nan_val(a) or is_zero_val(a):
            return math.nan
        return math.inf if a > 0 else -math.inf

    if isinstance(a, Fraction) and isinstance(b, Fraction):
        return a / b

    if isinstance(a, Fraction) and is_inf_val(b):
        return Fraction(0)

    res = float(a) / float(b)
    if math.isfinite(res) and res == 0.0:
        return Fraction(0)
    return res


@dataclass
class StepSnapshot:
    """ساختار نگهداری وضعیت کامل هر مرحله برای نمایش گرافیکی و خروجی گرفتن."""
    phase: str
    subtitle: str
    L: MatrixE
    U: MatrixE
    general_formula: str
    symbolic_formula: str
    numeric_formula: str
    numeric_color: str = "#15803D"
    hl_A: dict[tuple[int, int], str] = field(default_factory=dict)
    hl_L: dict[tuple[int, int], str] = field(default_factory=dict)
    hl_U: dict[tuple[int, int], str] = field(default_factory=dict)


def copy_matrix(M: MatrixE) -> MatrixE:
    """ایجاد کپی عمیق از ماتریس دو‌بعدی برای حفظ وضعیت مراحل قبلی."""
    return [row[:] for row in M]


def exact_det(M: list[list[Fraction]]) -> Fraction:
    """محاسبه دقیق دترمینان با حذف گاوسی روی اعداد گویا (بدون خطای اعشاری)."""
    n = len(M)
    A = [row[:] for row in M]
    det = Fraction(1)

    for col in range(n):
        pivot_row = next((r for r in range(col, n) if A[r][col] != 0), None)
        if pivot_row is None:
            return Fraction(0)

        if pivot_row != col:
            A[col], A[pivot_row] = A[pivot_row], A[col]
            det = -det

        pivot = A[col][col]
        det *= pivot

        for r in range(col + 1, n):
            factor = A[r][col] / pivot
            for c in range(col, n):
                A[r][c] -= factor * A[col][c]

    return det


def diagonal_minors(A: list[list[Fraction]]) -> list[Fraction]:
    """محاسبه کهادهای قطری M_ii با حذف سطر i و ستون i از ماتریس A."""
    n = len(A)
    minors: list[Fraction] = []
    for i in range(n):
        sub = [
            [A[r][c] for c in range(n) if c != i]
            for r in range(n) if r != i
        ]
        minors.append(exact_det(sub))
    return minors


def generate_valid_matrix(
    n: int,
    low: int = -5,
    high: int = 5,
    seed: int | None = None,
    max_attempts: int = 10_000,
) -> tuple[list[list[Fraction]], list[Fraction]]:
    """تولید ماتریس تصادفی n×n با شرط غیرصفر بودن تمام کهادهای قطری M_ii."""
    rng = random.Random(seed)
    for _ in range(max_attempts):
        A = [[Fraction(rng.randint(low, high)) for _ in range(n)] for _ in range(n)]
        minors = diagonal_minors(A)
        if all(m != 0 for m in minors):
            return A, minors
    raise RuntimeError(
        f"Failed to generate a valid {n}x{n} matrix within {max_attempts} attempts."
    )


def matmul_ext(L: MatrixE, U: MatrixE) -> list[list[ExtVal]]:
    """ضرب دو ماتریس با پشتیبانی از اعداد کسری و مقادیر بی‌نهایت/NaN."""
    n = len(L)
    result: list[list[ExtVal]] = []
    for i in range(n):
        row: list[ExtVal] = []
        for j in range(n):
            acc: ExtVal = Fraction(0)
            for s in range(n):
                lv = L[i][s]
                uv = U[s][j]
                assert lv is not None and uv is not None
                acc = ext_add(acc, ext_mul(lv, uv))
            row.append(acc)
        result.append(row)
    return result


# =============================================================================
# ۲. توابع قالب‌بندی Mathtext سازگار با Matplotlib و نمایش خوانای کسرها و بی‌نهایت
# =============================================================================

def fmt_tex(val: ExtVal) -> str:
    """تبدیل مقدار عددی یا بی‌نهایت به رشته Mathtext معتبر."""
    if is_nan_val(val):
        return r"\mathrm{NaN}"
    if is_inf_val(val):
        return r"\infty" if val > 0 else r"-\infty"
    assert isinstance(val, Fraction)
    if val.denominator == 1:
        return str(val.numerator)
    if val < 0:
        return rf"-\frac{{{abs(val.numerator)}}}{{{val.denominator}}}"
    return rf"\frac{{{val.numerator}}}{{{val.denominator}}}"


def fmt_tex_factor(val: ExtVal) -> str:
    """قرار دادن مقادیر منفی داخل پرانتز برای خوانایی در عبارات ضربی."""
    if is_nan_val(val):
        return r"\mathrm{NaN}"
    if is_inf_val(val):
        return r"\left(-\infty\right)" if val < 0 else r"\infty"
    s = fmt_tex(val)
    return rf"\left({s}\right)" if val < 0 else s


def fmt_compact_tex(val: ExtVal) -> str:
    """قالب‌بندی فشرده Mathtext برای مخرج کسرها (جلوگیری از کسرهای تودرتو)."""
    if is_nan_val(val):
        return r"\mathrm{NaN}"
    if is_inf_val(val):
        return r"\infty" if val > 0 else r"-\infty"
    assert isinstance(val, Fraction)
    if val.denominator == 1:
        return str(val.numerator)
    return f"{val.numerator}/{val.denominator}"


def fmt_inline(val: ExtVal) -> str:
    """قالب‌بندی متنی ساده برای ترمینال، زیرتیترها و نوار وضعیت."""
    if is_nan_val(val):
        return "NaN"
    if is_inf_val(val):
        return "inf" if val > 0 else "-inf"
    assert isinstance(val, Fraction)
    if val.denominator == 1:
        return str(val.numerator)
    return f"{val.numerator}/{val.denominator}"


def fmt_cell(val: ExtVal | None) -> tuple[str, bool]:
    """قالب‌بندی درایه برای نمایش در سلول ماتریس همراه با وضعیت فشرده‌سازی."""
    if val is None:
        return "?", False
    if is_nan_val(val):
        return "NaN", False
    if is_inf_val(val):
        return (r"$\infty$" if val > 0 else r"$-\infty$"), False
    assert isinstance(val, Fraction)
    if val.denominator == 1:
        return str(val.numerator), False

    # برای کسرهای با صورت یا مخرج ۵ رقمی و بیشتر از فرم خطی استفاده می‌شود
    max_digits = max(len(str(abs(val.numerator))), len(str(val.denominator)))
    if max_digits >= 5:
        return f"{val.numerator}/{val.denominator}", True
    return rf"${fmt_tex(val)}$", False


# =============================================================================
# ۳. اجرای الگوریتم کراوت (u_ii = 1) با مدیریت تقسیم بر صفر و ثبت تمام گام‌ها
# =============================================================================

def record_crout_steps(
    A: list[list[Fraction]],
    diag_minors: list[Fraction],
) -> list[StepSnapshot]:
    """اجرای گام‌به‌گام تجزیه کراوت؛ در صورت محور صفر، الگوریتم با ±∞ ادامه پیدا می‌کند."""
    n = len(A)
    L: MatrixE = [[None for _ in range(n)] for _ in range(n)]
    U: MatrixE = [[None for _ in range(n)] for _ in range(n)]

    # مقداردهی اولیه: مثلث بالای L صفر، مثلث پایین U صفر و قطر اصلی U برابر ۱
    for i in range(n):
        for j in range(n):
            if j > i:
                L[i][j] = Fraction(0)
            if j < i:
                U[i][j] = Fraction(0)
        U[i][i] = Fraction(1)

    steps: list[StepSnapshot] = []

    # بررسی شرط غیرصفر بودن تمام کهادهای قطری M_ii
    zero_minors = [idx for idx, m in enumerate(diag_minors, start=1) if m == 0]
    condition_holds = len(zero_minors) == 0

    minor_str = r",\ \ ".join(
        rf"M_{{{idx},{idx}}} = {fmt_tex(m)}" for idx, m in enumerate(diag_minors, start=1)
    )
    if condition_holds:
        init_subtitle = "Condition HOLDS: all diagonal minors M_ii (row i and col i removed) are non-zero"
        init_verdict = (
            r"Status:   Condition HOLDS (all $M_{ii} \neq 0$)   $\Rightarrow$   "
            r"$u_{ii} = 1,\ l_{ij} = 0\ (j>i),\ u_{ij} = 0\ (j<i)$"
        )
        init_color = "#15803D"
    else:
        failed_tex = r",\ ".join(rf"M_{{{k},{k}}} = 0" for k in zero_minors)
        init_subtitle = "Condition NOT met: at least one diagonal minor M_ii is zero (proceeding with Crout LU)"
        init_verdict = (
            rf"Status:   Condition NOT met (${failed_tex}$)   $\Rightarrow$   "
            r"Continuing LU ($c/0 \to \pm\infty$)"
        )
        init_color = "#DC2626"

    steps.append(
        StepSnapshot(
            phase="Initialization & Diagonal Minor Check",
            subtitle=init_subtitle,
            L=copy_matrix(L),
            U=copy_matrix(U),
            general_formula=(
                r"Condition Check:   $M_{ii} = \det(A^{(i,i)}) \neq 0$   "
                r"(delete row $i$ and col $i$,   $\forall\, i = 1,\dots,n$)"
            ),
            symbolic_formula=rf"${minor_str}$",
            numeric_formula=init_verdict,
            numeric_color=init_color,
        )
    )

    gen_L = (
        r"General (Column $k$ of $L$):   "
        r"$l_{ik} = a_{ik} - \sum_{s=1}^{k-1} l_{is}\, u_{sk} \quad (i = k,\dots,n)$"
    )
    gen_U = (
        r"General (Row $k$ of $U$):   "
        r"$u_{kj} = \frac{1}{l_{kk}} \left( a_{kj} - \sum_{s=1}^{k-1} l_{ks}\, u_{sj} \right) \quad (j = k+1,\dots,n)$"
    )

    for k in range(n):
        k1 = k + 1

        # --- بخش اول: محاسبه ستون k از ماتریس L ---
        for i in range(k, n):
            i1 = i + 1
            s_val: ExtVal = Fraction(0)
            for s in range(k):
                lv, uv = L[i][s], U[s][k]
                assert lv is not None and uv is not None
                s_val = ext_add(s_val, ext_mul(lv, uv))

            L[i][k] = ext_sub(A[i][k], s_val)
            entry_ok = is_finite_val(L[i][k])

            hl_A = {(i, k): "source"}
            hl_L = {(i, s): "row_L" for s in range(k)}
            hl_L[(i, k)] = "target" if entry_ok else "error"
            hl_U = {(s, k): "col_U" for s in range(k)}

            if k == 0:
                sym = rf"$l_{{{i1},{k1}}} = a_{{{i1},{k1}}}$   (empty sum)"
                num = rf"$l_{{{i1},{k1}}} = {fmt_tex(A[i][k])} = {fmt_tex(L[i][k])}$"
            else:
                sym_terms = " + ".join(
                    rf"l_{{{i1},{s+1}}} u_{{{s+1},{k1}}}" for s in range(k)
                )
                num_terms = " + ".join(
                    rf"{fmt_tex_factor(L[i][s])} \cdot {fmt_tex_factor(U[s][k])}"
                    for s in range(k)
                )
                wrap_sym = rf"\left({sym_terms}\right)" if k > 1 else sym_terms
                wrap_num = rf"\left({num_terms}\right)" if k > 1 else num_terms
                sym = rf"$l_{{{i1},{k1}}} = a_{{{i1},{k1}}} - {wrap_sym}$"
                num = rf"$l_{{{i1},{k1}}} = {fmt_tex(A[i][k])} - {wrap_num} = {fmt_tex(L[i][k])}$"

            sub = f"Target entry: L({i1}, {k1})"
            if not entry_ok:
                sub += f"  [NON-FINITE VALUE: {fmt_inline(L[i][k])}]"

            steps.append(
                StepSnapshot(
                    phase=f"Iteration k = {k1}  |  Computing Column {k1} of L",
                    subtitle=sub,
                    L=copy_matrix(L),
                    U=copy_matrix(U),
                    general_formula=gen_L,
                    symbolic_formula=sym,
                    numeric_formula=num,
                    numeric_color="#15803D" if entry_ok else "#DC2626",
                    hl_A=hl_A,
                    hl_L=hl_L,
                    hl_U=hl_U,
                )
            )

        # --- بخش دوم: محاسبه سطر k از ماتریس U (با مدیریت تقسیم بر صفر -> ±∞) ---
        pivot = L[k][k]
        assert pivot is not None
        pivot_is_zero = is_zero_val(pivot)

        for j in range(k + 1, n):
            j1 = j + 1
            s_val = Fraction(0)
            for s in range(k):
                lv, uv = L[k][s], U[s][j]
                assert lv is not None and uv is not None
                s_val = ext_add(s_val, ext_mul(lv, uv))

            numerator = ext_sub(A[k][j], s_val)
            U[k][j] = ext_div(numerator, pivot)
            entry_ok = is_finite_val(U[k][j])

            hl_A = {(k, j): "source"}
            hl_L = {(k, s): "row_L" for s in range(k)}
            hl_L[(k, k)] = "error" if pivot_is_zero else "pivot"
            hl_U = {(s, j): "col_U" for s in range(k)}
            hl_U[(k, j)] = "target" if entry_ok else "error"

            if k == 0:
                sym = rf"$u_{{{k1},{j1}}} = \frac{{a_{{{k1},{j1}}}}}{{l_{{{k1},{k1}}}}}$"
                num = rf"$u_{{{k1},{j1}}} = \frac{{{fmt_compact_tex(A[k][j])}}}{{{fmt_compact_tex(pivot)}}} = {fmt_tex(U[k][j])}$"
            else:
                sym_terms = " + ".join(
                    rf"l_{{{k1},{s+1}}} u_{{{s+1},{j1}}}" for s in range(k)
                )
                num_terms = " + ".join(
                    rf"{fmt_tex_factor(L[k][s])} \cdot {fmt_tex_factor(U[s][j])}"
                    for s in range(k)
                )
                wrap_sym = rf"\left({sym_terms}\right)" if k > 1 else sym_terms
                wrap_num = rf"\left({num_terms}\right)" if k > 1 else num_terms
                sym = rf"$u_{{{k1},{j1}}} = \frac{{1}}{{l_{{{k1},{k1}}}}} \left( a_{{{k1},{j1}}} - {wrap_sym} \right)$"
                num = rf"$u_{{{k1},{j1}}} = \frac{{1}}{{{fmt_compact_tex(pivot)}}} \left( {fmt_tex(A[k][j])} - {wrap_num} \right) = {fmt_tex(U[k][j])}$"

            sub = f"Target entry: U({k1}, {j1})  |  Pivot L({k1}, {k1}) = {fmt_inline(pivot)}"
            if pivot_is_zero:
                sub += f"  [DIVISION BY ZERO -> {fmt_inline(U[k][j])}]"
            elif not entry_ok:
                sub += f"  [NON-FINITE VALUE: {fmt_inline(U[k][j])}]"

            steps.append(
                StepSnapshot(
                    phase=f"Iteration k = {k1}  |  Computing Row {k1} of U",
                    subtitle=sub,
                    L=copy_matrix(L),
                    U=copy_matrix(U),
                    general_formula=gen_U,
                    symbolic_formula=sym,
                    numeric_formula=num,
                    numeric_color="#15803D" if entry_ok else "#DC2626",
                    hl_A=hl_A,
                    hl_L=hl_L,
                    hl_U=hl_U,
                )
            )

    # گام پایانی: صحت‌سنجی A = LU (یا گزارش بروز محور صفر و ∞)
    has_non_finite = any(
        not is_finite_val(L[i][j]) or not is_finite_val(U[i][j])
        for i in range(n) for j in range(n)
    )
    det_A = exact_det(A)
    prod_L: ExtVal = Fraction(1)
    for i in range(n):
        lv = L[i][i]
        assert lv is not None
        prod_L = ext_mul(prod_L, lv)

    diag_terms = r" \cdot ".join(fmt_tex_factor(L[i][i]) for i in range(n))

    if has_non_finite:
        hl_L_final = {
            (i, j): "error"
            for i in range(n) for j in range(n)
            if not is_finite_val(L[i][j]) or (i == j and is_zero_val(L[i][j]))
        }
        hl_U_final = {
            (i, j): "error"
            for i in range(n) for j in range(n)
            if not is_finite_val(U[i][j])
        }
        steps.append(
            StepSnapshot(
                phase="Factorization Finished with Zero Pivot (∞ / NaN)",
                subtitle="A zero pivot L(k, k) = 0 occurred — exact finite LU without pivoting does not exist",
                L=copy_matrix(L),
                U=copy_matrix(U),
                general_formula=(
                    r"Result:   Zero pivot encountered ($l_{kk} = 0$)   $\Rightarrow$   "
                    r"division by zero produced $\pm\infty$ / NaN"
                ),
                symbolic_formula=(
                    rf"$\prod_{{i=1}}^{{n}} l_{{ii}} = {diag_terms} = {fmt_tex(prod_L)}$"
                    rf"   (exact $\det(A) = {fmt_tex(det_A)}$)"
                ),
                numeric_formula=r"Reconstruction check:   $LU$ contains non-finite entries ($\infty$ / NaN)",
                numeric_color="#DC2626",
                hl_L=hl_L_final,
                hl_U=hl_U_final,
            )
        )
    else:
        LU = matmul_ext(L, U)
        max_err = max(abs(A[i][j] - LU[i][j]) for i in range(n) for j in range(n))
        steps.append(
            StepSnapshot(
                phase="Factorization Complete & Exact Verification",
                subtitle="Exact rational arithmetic — zero rounding error",
                L=copy_matrix(L),
                U=copy_matrix(U),
                general_formula=(
                    r"Result:   $A = LU$   with   $u_{ii} = 1$   and   "
                    r"$\det(A) = \prod_{i=1}^{n} l_{ii}$"
                ),
                symbolic_formula=(
                    rf"$\det(A) = {diag_terms} = {fmt_tex(prod_L)}$"
                    rf"   (exact: ${fmt_tex(det_A)}$)"
                ),
                numeric_formula=rf"Exact reconstruction error:   $\Vert A - LU \Vert_\infty = {fmt_tex(max_err)}$",
                numeric_color="#15803D",
                hl_L={(i, i): "pivot" for i in range(n)},
                hl_U={(i, i): "target" for i in range(n)},
            )
        )

    return steps


# =============================================================================
# ۴. لایه گرافیکی تعاملی + ویرایش کلیکی ماتریس A + پخش خودکار + PDF و GIF
# =============================================================================

# پالت رنگ برای تفکیک نقش هر درایه در ماتریس‌ها
ROLE_STYLE = {
    "default":  ("#FFFFFF", "#CBD5E1", "#0F172A", "normal"),
    "unknown":  ("#F1F5F9", "#CBD5E1", "#94A3B8", "normal"),
    "zero":     ("#F8FAFC", "#E2E8F0", "#94A3B8", "normal"),
    "target":   ("#BBF7D0", "#16A34A", "#14532D", "bold"),   # درایه در حال محاسبه
    "source":   ("#BFDBFE", "#2563EB", "#1E3A8A", "bold"),   # درایه متناظر در ماتریس A
    "row_L":    ("#FDE68A", "#D97706", "#78350F", "bold"),   # سطر مورد استفاده از L
    "col_U":    ("#E9D5FF", "#9333EA", "#581C87", "bold"),   # ستون مورد استفاده از U
    "pivot":    ("#FED7AA", "#EA580C", "#7C2D12", "bold"),   # درایه محوری l_kk
    "error":    ("#FECACA", "#DC2626", "#991B1B", "bold"),   # خطای تقسیم بر صفر / بی‌نهایت
    "error_bg": ("#FEF2F2", "#F87171", "#B91C1C", "bold"),   # باقی‌مانده درایه‌های ∞/NaN در مراحل بعد
    "editing":  ("#E0F2FE", "#0284C7", "#0C4A6E", "bold"),   # سلول در حال ویرایش دستی در A
}


class CroutVisualizer:
    """نمایشگر گرافیکی تعاملی تجزیه کراوت با امکان ویرایش کلیکی درایه‌های ماتریس A."""

    def __init__(
        self,
        A: list[list[Fraction]],
        diag_minors: list[Fraction],
        low: int = -5,
        high: int = 5,
    ) -> None:
        self.n = len(A)
        self.low = low
        self.high = high
        self.A = A
        self.diag_minors = diag_minors
        self.steps = record_crout_steps(self.A, self.diag_minors)
        self.idx = 0
        self.is_playing = False
        self.is_exporting = False

        # وضعیت ویرایش دستی درایه‌های ماتریس A با کلیک
        self.editing_cell: tuple[int, int] | None = None
        self.edit_buffer: str = ""
        self.edit_fresh: bool = False

        self._setup_figure()
        self._render()

    def _setup_figure(self) -> None:
        """چیدمان کامل پنجره، بنر شرط کهادهای قطری، نوار پیشرفت، ماتریس‌ها و دکمه‌ها."""
        self.fig = plt.figure(figsize=(14.4, 9.0), facecolor="#F8FAFC")
        if self.fig.canvas.manager is not None:
            self.fig.canvas.manager.set_window_title(
                "Crout LU Decomposition Visualizer (u_ii = 1, Exact Fractions & Live Edit)"
            )

        gs = GridSpec(
            2, 5,
            figure=self.fig,
            height_ratios=[1.55, 1.0],
            width_ratios=[1.0, 0.13, 1.0, 0.13, 1.0],
            left=0.04, right=0.96, top=0.835, bottom=0.165,
            wspace=0.04, hspace=0.16,
        )

        self.ax_A = self.fig.add_subplot(gs[0, 0])
        self.ax_eq = self.fig.add_subplot(gs[0, 1])
        self.ax_L = self.fig.add_subplot(gs[0, 2])
        self.ax_mul = self.fig.add_subplot(gs[0, 3])
        self.ax_U = self.fig.add_subplot(gs[0, 4])
        self.ax_formula = self.fig.add_subplot(gs[1, :])

        # نمادهای ثابت = و × بین ماتریس‌ها
        for ax, sym in ((self.ax_eq, "="), (self.ax_mul, r"$\times$")):
            ax.axis("off")
            ax.text(0.5, 0.5, sym, ha="center", va="center", fontsize=22, color="#334155")

        # تیتر اصلی، زیرتیتر و بنر وضعیت شرط کهادهای قطری (سبز یا قرمز)
        self.title_txt = self.fig.text(
            0.5, 0.963, "", ha="center", va="center",
            fontsize=14, fontweight="bold", color="#0F172A",
        )
        self.subtitle_txt = self.fig.text(
            0.5, 0.929, "", ha="center", va="center",
            fontsize=10.2, color="#475569",
        )
        self.cond_badge_txt = self.fig.text(
            0.5, 0.892, "", ha="center", va="center",
            fontsize=9.5 if self.n <= 4 else 8.6, fontweight="bold", color="#15803D",
            bbox=dict(
                boxstyle="round,pad=0.28,rounding_size=0.35",
                facecolor="#DCFCE7", edgecolor="#16A34A", linewidth=1.2,
            ),
        )

        # نوار پیشرفت باریک زیر بنر وضعیت
        self.ax_prog = self.fig.add_axes([0.04, 0.858, 0.92, 0.010])
        self.ax_prog.set_xlim(0, 1)
        self.ax_prog.set_ylim(0, 1)
        self.ax_prog.axis("off")

        self.default_status = (
            "Click any cell in Matrix A to edit   |   ← / → (Step)   |   "
            "P (Play/Pause)   |   Home / End   |   R (New Matrix)"
        )
        self.status_txt = self.fig.text(
            0.5, 0.016, self.default_status,
            ha="center", va="center", fontsize=9.2, color="#64748B",
        )

        self._draw_legend()

        # تعریف دکمه‌های کنترلی در پایین صفحه
        btn_specs = [
            ([0.060, 0.045, 0.120, 0.048], "◀  Previous",    "#E2E8F0", "#CBD5E1", "#0F172A"),
            ([0.204, 0.045, 0.120, 0.048], "▶  Play",        "#0284C7", "#0369A1", "#FFFFFF"),
            ([0.348, 0.045, 0.120, 0.048], "Next  ▶",        "#2563EB", "#1D4ED8", "#FFFFFF"),
            ([0.492, 0.045, 0.160, 0.048], "New Matrix (R)", "#0F766E", "#115E59", "#FFFFFF"),
            ([0.676, 0.045, 0.120, 0.048], "Save PDF",       "#B91C1C", "#991B1B", "#FFFFFF"),
            ([0.820, 0.045, 0.120, 0.048], "Save GIF",       "#7C3AED", "#6D28D9", "#FFFFFF"),
        ]

        self.button_axes: list[plt.Axes] = []
        buttons: list[Button] = []
        for rect, label, color, hover, text_color in btn_specs:
            ax_b = self.fig.add_axes(rect)
            btn = Button(ax_b, label, color=color, hovercolor=hover)
            btn.label.set_color(text_color)
            btn.label.set_fontweight("bold")
            self.button_axes.append(ax_b)
            buttons.append(btn)

        (
            self.btn_prev,
            self.btn_play,
            self.btn_next,
            self.btn_new,
            self.btn_pdf,
            self.btn_gif,
        ) = buttons

        self.btn_prev.on_clicked(lambda _: self._manual_move(-1))
        self.btn_play.on_clicked(lambda _: self._toggle_play())
        self.btn_next.on_clicked(lambda _: self._manual_move(+1))
        self.btn_new.on_clicked(lambda _: self._regenerate())
        self.btn_pdf.on_clicked(lambda _: self._export_pdf())
        self.btn_gif.on_clicked(lambda _: self._export_gif())

        # تایمر پخش خودکار
        self.timer = self.fig.canvas.new_timer(interval=1600)
        self.timer.add_callback(self._on_timer_tick)

        # اتصال رویدادهای کلیک ماوس و کیبورد
        self.fig.canvas.mpl_connect("button_press_event", self._on_click)
        self.fig.canvas.mpl_connect("key_press_event", self._on_key)
        self.fig.canvas.mpl_connect("close_event", lambda _: self._stop_play())

    def _draw_legend(self) -> None:
        """رسم راهنمای رنگ‌ها شامل وضعیت‌های عادی و خطای تقسیم بر صفر (∞/NaN)."""
        ax_leg = self.fig.add_axes([0.03, 0.108, 0.94, 0.035])
        ax_leg.axis("off")
        ax_leg.set_xlim(0, 1)
        ax_leg.set_ylim(0, 1)

        items = [
            ("target", "Target entry"),
            ("source", "Source in A"),
            ("row_L", "Used row in L"),
            ("col_U", "Used col in U"),
            ("pivot", "Pivot l_kk"),
            ("error", "Div by 0 / ∞ / NaN"),
        ]
        start_x = 0.03
        step_x = 0.160
        for idx, (role, label) in enumerate(items):
            x = start_x + idx * step_x
            fc, ec, _, _ = ROLE_STYLE[role]
            ax_leg.add_patch(
                Rectangle((x, 0.2), 0.020, 0.6, facecolor=fc, edgecolor=ec, linewidth=1.4)
            )
            ax_leg.text(x + 0.027, 0.5, label, va="center", ha="left", fontsize=9.0, color="#334155")

    def _update_condition_badge(self) -> None:
        """به‌روزرسانی نوار رنگی شرط کهادهای قطری (سبز در صورت برقراری، قرمز در صورت نقض)."""
        zero_indices = [idx for idx, m in enumerate(self.diag_minors, start=1) if m == 0]
        if not zero_indices:
            vals = ", ".join(f"M({i},{i})={fmt_inline(m)}" for i, m in enumerate(self.diag_minors, start=1))
            self.cond_badge_txt.set_text(f"Condition HOLDS (all M_ii != 0):  {vals}")
            self.cond_badge_txt.set_color("#15803D")
            self.cond_badge_txt.set_bbox(
                dict(
                    boxstyle="round,pad=0.28,rounding_size=0.35",
                    facecolor="#DCFCE7", edgecolor="#16A34A", linewidth=1.2,
                )
            )
        else:
            failed = ", ".join(f"M({k},{k})=0" for k in zero_indices)
            self.cond_badge_txt.set_text(
                f"Condition NOT MET ({failed})  —  Continuing LU (division by 0 => ∞)"
            )
            self.cond_badge_txt.set_color("#B91C1C")
            self.cond_badge_txt.set_bbox(
                dict(
                    boxstyle="round,pad=0.28,rounding_size=0.35",
                    facecolor="#FEE2E2", edgecolor="#DC2626", linewidth=1.3,
                )
            )

    def _draw_progress_bar(self) -> None:
        """به‌روزرسانی نوار پیشرفت متناسب با شماره گام فعلی."""
        self.ax_prog.clear()
        self.ax_prog.set_xlim(0, 1)
        self.ax_prog.set_ylim(0, 1)
        self.ax_prog.axis("off")

        total = max(1, len(self.steps) - 1)
        ratio = self.idx / total

        self.ax_prog.add_patch(Rectangle((0, 0), 1.0, 1.0, facecolor="#E2E8F0", edgecolor="none"))
        if ratio > 0:
            bar_color = "#16A34A" if self.idx == total else "#2563EB"
            self.ax_prog.add_patch(Rectangle((0, 0), ratio, 1.0, facecolor=bar_color, edgecolor="none"))

    def _draw_matrix(
        self,
        ax: plt.Axes,
        M: MatrixE,
        title: str,
        highlights: dict[tuple[int, int], str],
        is_matrix_A: bool = False,
    ) -> None:
        """رسم یک ماتریس همراه با کروشه‌های استاندارد، هایلایت‌ها و نمایشگر سلول در حال ویرایش."""
        ax.clear()
        ax.set_facecolor("#F8FAFC")
        n = len(M)
        ax.set_xlim(-0.22, n + 0.22)
        ax.set_ylim(-0.15, n + 0.35)
        ax.set_aspect("equal")
        ax.axis("off")

        ax.text(
            n / 2, n + 0.16, title, ha="center", va="center",
            fontsize=11.5, fontweight="bold", color="#1E293B",
        )

        base_font = max(7.5, min(13.0, 16.0 - n * 1.15))

        for i in range(n):
            for j in range(n):
                val = M[i][j]
                y = n - 1 - i
                being_edited = is_matrix_A and self.editing_cell == (i, j)

                if being_edited:
                    role = "editing"
                elif (i, j) in highlights:
                    role = highlights[(i, j)]
                elif val is None:
                    role = "unknown"
                elif not is_finite_val(val):
                    role = "error_bg"
                elif val == 0:
                    role = "zero"
                else:
                    role = "default"

                fc, ec, tc, fw = ROLE_STYLE[role]
                lw = 2.8 if being_edited else (2.2 if (i, j) in highlights else 0.9)

                ax.add_patch(
                    Rectangle(
                        (j + 0.04, y + 0.04), 0.92, 0.92,
                        facecolor=fc, edgecolor=ec, linewidth=lw,
                    )
                )

                if being_edited:
                    label = f"{self.edit_buffer}|"
                    cell_font = max(7.0, base_font - (1.5 if len(label) > 5 else 0.0))
                else:
                    label, is_compact = fmt_cell(val)
                    cell_font = base_font
                    if is_compact:
                        cell_font = max(6.0, base_font - 3.5)
                    elif isinstance(val, Fraction) and val.denominator != 1:
                        digits = max(len(str(abs(val.numerator))), len(str(val.denominator)))
                        if digits >= 4:
                            cell_font = max(6.5, base_font - 2.8)
                        elif digits == 3:
                            cell_font = max(7.0, base_font - 1.8)
                        else:
                            cell_font = max(7.5, base_font - 0.8)

                ax.text(
                    j + 0.5, y + 0.5, label,
                    ha="center", va="center",
                    fontsize=cell_font, fontweight=fw, color=tc,
                )

        # رسم کروشه‌های چپ و راست دور ماتریس
        b_color, b_lw = "#334155", 2.0
        ax.plot([0.08, -0.06, -0.06, 0.08], [0, 0, n, n], color=b_color, lw=b_lw)
        ax.plot([n - 0.08, n + 0.06, n + 0.06, n - 0.08], [0, 0, n, n], color=b_color, lw=b_lw)

    def _draw_formula_box(self, step: StepSnapshot) -> None:
        """رسم کادر سه‌سطحی فرمول‌ها (فرمول کلی، بسط نمادین، نتیجه عددی دقیق)."""
        ax = self.ax_formula
        ax.clear()
        ax.set_facecolor("#F8FAFC")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        box = FancyBboxPatch(
            (0.01, 0.04), 0.98, 0.92,
            boxstyle="round,pad=0.02,rounding_size=0.03",
            facecolor="#FFFFFF", edgecolor="#CBD5E1", linewidth=1.4,
        )
        ax.add_patch(box)

        # تنظیم هوشمند اندازه فونت برای عبارات طولانی در ابعاد بزرگ‌تر (مثل 5×5)
        def dyn_size(s: str, base: float) -> float:
            if len(s) > 260:
                return max(7.2, base - 4.8)
            if len(s) > 190:
                return max(8.0, base - 3.8)
            if len(s) > 130:
                return max(9.0, base - 2.5)
            if len(s) > 95:
                return max(10.0, base - 1.5)
            return base

        ax.text(
            0.5, 0.79, step.general_formula,
            ha="center", va="center",
            fontsize=dyn_size(step.general_formula, 12.0), color="#0F172A",
        )
        ax.plot([0.05, 0.95], [0.59, 0.59], color="#E2E8F0", lw=1.0)
        ax.text(
            0.5, 0.43, step.symbolic_formula,
            ha="center", va="center",
            fontsize=dyn_size(step.symbolic_formula, 12.0), color="#1D4ED8",
        )
        ax.text(
            0.5, 0.17, step.numeric_formula,
            ha="center", va="center",
            fontsize=dyn_size(step.numeric_formula, 12.0), color=step.numeric_color,
        )

    def _set_status(self, msg: str, color: str = "#64748B") -> None:
        """به‌روزرسانی متن و رنگ نوار وضعیت پایین پنجره."""
        self.status_txt.set_text(msg)
        self.status_txt.set_color(color)
        self.fig.canvas.draw()
        self.fig.canvas.flush_events()

    def _set_controls_visible(self, visible: bool) -> None:
        """مخفی یا نمایان کردن دکمه‌ها هنگام ذخیره تمیز PDF و GIF."""
        for ax_b in self.button_axes:
            ax_b.set_visible(visible)
        self.status_txt.set_visible(visible)

    def _render(self) -> None:
        """بازطراحی کامل پنجره بر اساس گام فعلی و وضعیت ویرایش."""
        step = self.steps[self.idx]
        total = len(self.steps) - 1

        self.title_txt.set_text(f"Step {self.idx} / {total}  —  {step.phase}")
        self.subtitle_txt.set_text(step.subtitle)

        self._update_condition_badge()
        self._draw_progress_bar()

        title_A = "Matrix A" if self.is_exporting else "Matrix A  (click cell to edit)"
        self._draw_matrix(self.ax_A, self.A, title_A, step.hl_A, is_matrix_A=True)
        self._draw_matrix(self.ax_L, step.L, "Matrix L", step.hl_L)
        self._draw_matrix(self.ax_U, step.U, r"Matrix U  ($u_{ii} = 1$)", step.hl_U)
        self._draw_formula_box(step)

        self.fig.canvas.draw_idle()

    # --- منطق ویرایش کلیکی درایه‌های ماتریس A ---

    def _start_edit(self, i: int, j: int) -> None:
        """شروع حالت ویرایش برای سلول (i, j) در ماتریس A."""
        self._stop_play()
        self.editing_cell = (i, j)
        self.edit_buffer = fmt_inline(self.A[i][j])
        self.edit_fresh = True
        self._render()
        self._set_status(
            f"Editing A({i + 1}, {j + 1}): type an integer, decimal, or fraction (e.g. -3, 5/2) -> Enter to apply, Esc to cancel.",
            "#0284C7",
        )

    def _cancel_edit(self, restore_status: bool = True) -> None:
        """لغو ویرایش فعلی بدون تغییر در ماتریس A."""
        if self.editing_cell is not None:
            self.editing_cell = None
            self.edit_buffer = ""
            self.edit_fresh = False
            self._render()
            if restore_status:
                self._set_status(self.default_status, "#64748B")

    def _commit_edit(self) -> bool:
        """اعتبارسنجی مقدار تایپ‌شده، به‌روزرسانی ماتریس A و بازمحاسبه کامل مراحل."""
        if self.editing_cell is None:
            return True

        raw = self.edit_buffer.strip()
        try:
            new_val = Fraction(raw)
        except (ValueError, ZeroDivisionError):
            self._set_status(
                f"Invalid input '{raw}'. Enter an integer, decimal, or fraction like 3/2 (Esc to cancel).",
                "#DC2626",
            )
            return False

        i, j = self.editing_cell
        self.A[i][j] = new_val
        self.editing_cell = None
        self.edit_buffer = ""
        self.edit_fresh = False

        # بازمحاسبه کهادهای قطری و کل مراحل تجزیه کراوت
        self.diag_minors = diagonal_minors(self.A)
        self.steps = record_crout_steps(self.A, self.diag_minors)
        self.idx = min(self.idx, len(self.steps) - 1)

        print_matrix_summary(self.A, self.diag_minors)
        self._render()
        self._set_status(
            f"Updated A({i + 1}, {j + 1}) = {fmt_inline(new_val)} and recalculated diagonal minors & Crout LU.",
            "#0F766E",
        )
        return True

    def _on_click(self, event) -> None:
        """تشخیص کلیک روی سلول‌های ماتریس A جهت انتخاب و ویرایش دستی."""
        if event.button != 1:
            return

        if event.inaxes == self.ax_A and event.xdata is not None and event.ydata is not None:
            j = int(math.floor(event.xdata))
            i = self.n - 1 - int(math.floor(event.ydata))
            if 0 <= i < self.n and 0 <= j < self.n:
                if self.editing_cell is not None and self.editing_cell != (i, j):
                    if not self._commit_edit():
                        return
                self._start_edit(i, j)
                return

        if self.editing_cell is not None and event.inaxes != self.ax_A:
            if not self._commit_edit():
                self._cancel_edit()

    # --- کنترل پخش خودکار، جابه‌جایی و خروجی گرفتن ---

    def _stop_play(self) -> None:
        """توقف تایمر پخش خودکار."""
        if self.is_playing:
            self.is_playing = False
            self.timer.stop()
            self.btn_play.label.set_text("▶  Play")
            self.fig.canvas.draw_idle()

    def _toggle_play(self) -> None:
        """شروع یا توقف پخش خودکار اسلایدها."""
        self._cancel_edit(restore_status=False)
        if self.is_playing:
            self._stop_play()
            self._set_status("Playback paused.", "#64748B")
            return

        if self.idx >= len(self.steps) - 1:
            self.idx = 0
            self._render()

        self.is_playing = True
        self.btn_play.label.set_text("❚❚  Pause")
        self.timer.start()
        self._set_status("Playing step-by-step animation... Press P to pause.", "#0284C7")

    def _on_timer_tick(self) -> None:
        """پیشروی خودکار به گام بعدی در هر تیک تایمر."""
        if not self.is_playing:
            return
        if self.idx < len(self.steps) - 1:
            self.idx += 1
            self._render()
        else:
            self._stop_play()
            self._set_status("Animation finished.", "#15803D")

    def _manual_move(self, delta: int) -> None:
        """جابه‌جایی دستی بین مراحل."""
        self._stop_play()
        new_idx = max(0, min(len(self.steps) - 1, self.idx + delta))
        if new_idx != self.idx:
            self.idx = new_idx
            self._render()

    def _regenerate(self) -> None:
        """تولید ماتریس تصادفی جدید با کهادهای قطری غیرصفر و بازسازی مراحل."""
        self._cancel_edit(restore_status=False)
        self._stop_play()
        self.A, self.diag_minors = generate_valid_matrix(self.n, low=self.low, high=self.high)
        self.steps = record_crout_steps(self.A, self.diag_minors)
        self.idx = 0
        self._render()
        print_matrix_summary(self.A, self.diag_minors)
        self._set_status(
            "Generated a new random matrix with non-zero diagonal minors M_ii.",
            "#0F766E",
        )

    def _export_pdf(self) -> None:
        """ذخیره تمام مراحل به صورت یک فایل PDF چندصفحه‌ای تمیز."""
        self._cancel_edit(restore_status=False)
        self._stop_play()
        ts = datetime.now().strftime("%H%M%S")
        filename = f"crout_lu_{self.n}x{self.n}_{ts}.pdf"
        self._set_status(f"Exporting {len(self.steps)} pages to {filename} ...", "#1D4ED8")

        saved_idx = self.idx
        try:
            self.is_exporting = True
            self._set_controls_visible(False)
            with PdfPages(filename) as pdf:
                for i in range(len(self.steps)):
                    self.idx = i
                    self._render()
                    self.fig.canvas.draw()
                    pdf.savefig(self.fig, facecolor=self.fig.get_facecolor())
            print(f"[OK] PDF saved successfully: {filename}")
            status_msg = f"PDF saved successfully: {filename}"
            status_color = "#15803D"
        except Exception as exc:
            print(f"[ERROR] PDF export failed: {exc}")
            status_msg = f"PDF export failed: {exc}"
            status_color = "#DC2626"
        finally:
            self.is_exporting = False
            self.idx = saved_idx
            self._set_controls_visible(True)
            self._render()

        self._set_status(status_msg, status_color)

    def _export_gif(self, frame_ms: int = 1800) -> None:
        """ذخیره تمام مراحل به صورت انیمیشن GIF."""
        self._cancel_edit(restore_status=False)
        self._stop_play()
        try:
            from PIL import Image
        except ImportError:
            msg = "Pillow is required for GIF export. Install it with: pip install pillow"
            print(f"[ERROR] {msg}")
            self._set_status(msg, "#DC2626")
            return

        ts = datetime.now().strftime("%H%M%S")
        filename = f"crout_lu_{self.n}x{self.n}_{ts}.gif"
        self._set_status(f"Rendering {len(self.steps)} frames to {filename} ...", "#7C3AED")

        saved_idx = self.idx
        frames = []
        try:
            self.is_exporting = True
            self._set_controls_visible(False)
            for i in range(len(self.steps)):
                self.idx = i
                self._render()
                with io.BytesIO() as buf:
                    self.fig.savefig(
                        buf, format="png", dpi=130, facecolor=self.fig.get_facecolor()
                    )
                    buf.seek(0)
                    with Image.open(buf) as img:
                        frames.append(img.convert("RGB").copy())

            durations = [frame_ms] * len(frames)
            if durations:
                durations[0] = int(frame_ms * 1.4)
                durations[-1] = int(frame_ms * 2.0)

            frames[0].save(
                filename,
                save_all=True,
                append_images=frames[1:],
                duration=durations,
                loop=0,
                optimize=True,
            )
            print(f"[OK] GIF saved successfully: {filename}")
            status_msg = f"GIF saved successfully: {filename}"
            status_color = "#15803D"
        except Exception as exc:
            print(f"[ERROR] GIF export failed: {exc}")
            status_msg = f"GIF export failed: {exc}"
            status_color = "#DC2626"
        finally:
            self.is_exporting = False
            self.idx = saved_idx
            self._set_controls_visible(True)
            self._render()

        self._set_status(status_msg, status_color)

    def _on_key(self, event) -> None:
        """مدیریت کلیدهای کیبورد (در حالت ویرایش برای تایپ عدد، و در حالت عادی برای میانبرها)."""
        key = event.key
        if not key:
            return

        # اگر یک سلول از ماتریس A در حال ویرایش باشد، کلیدها فقط برای ویرایش مصرف می‌شوند
        if self.editing_cell is not None:
            if key == "escape":
                self._cancel_edit()
            elif key in ("enter", "return"):
                self._commit_edit()
            elif key == "backspace":
                self.edit_fresh = False
                self.edit_buffer = self.edit_buffer[:-1]
                self._render()
            elif len(key) == 1 and key in "0123456789-/.":
                if self.edit_fresh:
                    self.edit_buffer = key
                    self.edit_fresh = False
                else:
                    self.edit_buffer += key
                self._render()
            return

        # کلیدهای میانبر در حالت عادی
        if key in ("right", " "):
            self._manual_move(+1)
        elif key == "left":
            self._manual_move(-1)
        elif key in ("p", "P"):
            self._toggle_play()
        elif key == "home":
            self._stop_play()
            self.idx = 0
            self._render()
        elif key == "end":
            self._stop_play()
            self.idx = len(self.steps) - 1
            self._render()
        elif key in ("r", "R"):
            self._regenerate()

    def show(self) -> None:
        """نمایش پنجره تعاملی برنامه."""
        plt.show()


# =============================================================================
# ۵. رابط خط فرمان (دریافت ورودی و چاپ گزارش کهادهای قطری در ترمینال)
# =============================================================================

def prompt_matrix_size() -> int:
    """دریافت ایمن ابعاد ماتریس از کاربر."""
    while True:
        raw = input("Enter matrix dimension n (recommended: 3 or 4, default=3): ").strip()
        if not raw:
            return 3
        try:
            n = int(raw)
            if n >= 2:
                return n
            print("Please enter an integer greater than or equal to 2.")
        except ValueError:
            print("Invalid input. Please enter a valid integer.")


def prompt_custom_matrix(n: int) -> list[list[Fraction]]:
    """دریافت دستی درایه‌های ماتریس n×n از کاربر (پشتیبانی از اعداد صحیح، اعشاری و کسری)."""
    print(f"\nEnter the {n}x{n} matrix row by row (space-separated integers or fractions like 3/2):")
    A: list[list[Fraction]] = []
    for i in range(n):
        while True:
            raw = input(f"  Row {i + 1}: ").strip().split()
            if len(raw) != n:
                print(f"  Expected exactly {n} entries. Please try again.")
                continue
            try:
                A.append([Fraction(tok) for tok in raw])
                break
            except ValueError:
                print("  Invalid number format. Use integers or fractions (e.g., -2, 5, 3/4).")
    return A


def print_matrix_summary(A: list[list[Fraction]], diag_minors: list[Fraction]) -> None:
    """چاپ ماتریس A و نتیجه بررسی کهادهای قطری M_ii در ترمینال."""
    n = len(A)
    print("\n" + "=" * 60)
    print(f"Selected {n}x{n} Matrix A:")
    for row in A:
        formatted = "  ".join(f"{fmt_inline(val):>6}" for val in row)
        print(f"  | {formatted} |")

    print("\nDiagonal Minors Check (delete row i & col i):")
    for idx, m in enumerate(diag_minors, start=1):
        status = "[OK]" if m != 0 else "[ZERO - CONDITION FAILED]"
        print(f"  M({idx},{idx}) = det(A^({idx},{idx})) = {fmt_inline(m)}   {status}")

    if all(m != 0 for m in diag_minors):
        print("\n[OK] Condition HOLDS: all diagonal minors M_ii are non-zero.")
    else:
        print("\n[WARNING] Condition NOT MET: at least one M_ii is zero.")
        print("          Proceeding with Crout LU anyway (division by 0 -> +/-inf).")
    print("=" * 60)


def main() -> None:
    """نقطه ورود برنامه: تولید تصادفی یا دریافت دستی ماتریس و باز کردن پنجره گرافیکی."""
    print("=== Crout LU Decomposition (u_ii = 1) — Exact Interactive Visualizer ===")
    n = prompt_matrix_size()

    while True:
        mode = input(
            "Select matrix source — [1] Random matrix (default), [2] Custom matrix: "
        ).strip()
        if mode in ("", "1"):
            A, diag_minors = generate_valid_matrix(n, low=-5, high=5)
            break
        if mode == "2":
            A = prompt_custom_matrix(n)
            diag_minors = diagonal_minors(A)
            break
        print("Invalid choice. Please enter 1 or 2.")

    print_matrix_summary(A, diag_minors)
    print("Launching interactive visualizer window...")

    viz = CroutVisualizer(A=A, diag_minors=diag_minors, low=-5, high=5)
    viz.show()


if __name__ == "__main__":
    main()