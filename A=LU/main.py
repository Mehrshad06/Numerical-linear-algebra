from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from fractions import Fraction
import io
import random
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.widgets import Button

# تعریف نوع داده برای ماتریس کسری که می‌تواند شامل درایه‌های نامشخص (None) باشد
MatrixF = list[list[Fraction | None]]


# =============================================================================
# ۱. لایه محاسبات دقیق ریاضی (حساب گویای بدون خطای گرد کردن با Fraction)
# =============================================================================

@dataclass
class StepSnapshot:
    """ساختار نگهداری وضعیت کامل هر مرحله برای نمایش گرافیکی و خروجی گرفتن."""
    phase: str
    subtitle: str
    L: MatrixF
    U: MatrixF
    general_formula: str
    symbolic_formula: str
    numeric_formula: str
    hl_A: dict[tuple[int, int], str] = field(default_factory=dict)
    hl_L: dict[tuple[int, int], str] = field(default_factory=dict)
    hl_U: dict[tuple[int, int], str] = field(default_factory=dict)


def copy_matrix(M: MatrixF) -> MatrixF:
    """ایجاد کپی عمیق از ماتریس دو‌بعدی برای جلوگیری از تغییر وضعیت مراحل قبلی."""
    return [row[:] for row in M]


def exact_det(M: list[list[Fraction]]) -> Fraction:
    """محاسبه دقیق دترمینان با حذف گاوسی روی اعداد گویا (بدون خطای ممیز شناور)."""
    n = len(M)
    A = [row[:] for row in M]
    det = Fraction(1)

    for col in range(n):
        # پیدا کردن اولین درایه غیرصفر در ستون جاری برای محورگیری
        pivot_row = next((r for r in range(col, n) if A[r][col] != 0), None)
        if pivot_row is None:
            return Fraction(0)

        # جابه‌جایی سطرها در صورت نیاز و قرینه کردن علامت دترمینان
        if pivot_row != col:
            A[col], A[pivot_row] = A[pivot_row], A[col]
            det = -det

        pivot = A[col][col]
        det *= pivot

        # حذف درایه‌های زیر محور در ستون جاری
        for r in range(col + 1, n):
            factor = A[r][col] / pivot
            for c in range(col, n):
                A[r][c] -= factor * A[col][c]

    return det


def leading_principal_minors(A: list[list[Fraction]]) -> list[Fraction]:
    """محاسبه تمام کهادهای پیشرو (Leading Principal Minors) از مرتبه ۱ تا n."""
    n = len(A)
    return [
        exact_det([[A[i][j] for j in range(k)] for i in range(k)])
        for k in range(1, n + 1)
    ]


def generate_valid_matrix(
    n: int,
    low: int = -5,
    high: int = 5,
    seed: int | None = None,
    max_attempts: int = 10_000,
) -> tuple[list[list[Fraction]], list[Fraction]]:
    """تولید ماتریس تصادفی n×n با شرط غیرصفر بودن تمام کهادهای پیشرو."""
    rng = random.Random(seed)
    for _ in range(max_attempts):
        A = [[Fraction(rng.randint(low, high)) for _ in range(n)] for _ in range(n)]
        minors = leading_principal_minors(A)
        if all(m != 0 for m in minors):
            return A, minors
    raise RuntimeError(
        f"Failed to generate a valid {n}x{n} matrix within {max_attempts} attempts."
    )


def matmul_exact(L: MatrixF, U: MatrixF) -> list[list[Fraction]]:
    """محاسبه دقیق حاصل‌ضرب دو ماتریس کسری برای صحت‌سنجی نهایی A = LU."""
    n = len(L)
    result: list[list[Fraction]] = []
    for i in range(n):
        row = []
        for j in range(n):
            val = sum((L[i][s] * U[s][j] for s in range(n)), Fraction(0))
            row.append(val)
        result.append(row)
    return result


# =============================================================================
# ۲. توابع قالب‌بندی LaTeX و نمایش خوانای اعداد کسری
# =============================================================================

def fmt_tex(val: Fraction) -> str:
    """تبدیل عدد کسری به رشته LaTeX استاندارد (مثلاً -\\frac{7}{3} یا 4)."""
    if val.denominator == 1:
        return str(val.numerator)
    if val < 0:
        return rf"-\frac{{{abs(val.numerator)}}}{{{val.denominator}}}"
    return rf"\frac{{{val.numerator}}}{{{val.denominator}}}"


def fmt_tex_factor(val: Fraction) -> str:
    """قرار دادن اعداد منفی داخل پرانتز برای خوانایی بهتر در عبارات ضربی."""
    s = fmt_tex(val)
    return rf"\left({s}\right)" if val < 0 else s


def fmt_inline(val: Fraction) -> str:
    """قالب‌بندی خطی فشرده برای جلوگیری از ایجاد کسرهای تو در توی ناخوانا."""
    if val.denominator == 1:
        return str(val.numerator)
    return f"{val.numerator}/{val.denominator}"


def fmt_cell(val: Fraction | None) -> tuple[str, bool]:
    """قالب‌بندی درایه برای نمایش در سلول ماتریس همراه با وضعیت فشرده‌سازی."""
    if val is None:
        return "?", False
    if val.denominator == 1:
        return str(val.numerator), False

    # اگر صورت یا مخرج بیش از ۴ رقم داشته باشد، برای جلوگیری از سرریز به فرم خطی نمایش داده می‌شود
    max_digits = max(len(str(abs(val.numerator))), len(str(val.denominator)))
    if max_digits >= 5:
        return f"{val.numerator}/{val.denominator}", True
    return rf"${fmt_tex(val)}$", False


# =============================================================================
# ۳. اجرای الگوریتم کراوت (u_ii = 1) و ثبت اسنپ‌شات تمام گام‌ها
# =============================================================================

def record_crout_steps(
    A: list[list[Fraction]],
    minors: list[Fraction],
) -> list[StepSnapshot]:
    """اجرای گام‌به‌گام تجزیه کراوت و ذخیره فرمول‌های کلی، نمادین و عددی هر مرحله."""
    n = len(A)
    L: MatrixF = [[None for _ in range(n)] for _ in range(n)]
    U: MatrixF = [[None for _ in range(n)] for _ in range(n)]

    # مقداردهی اولیه درایه‌های معلوم: مثلث بالای L صفر، مثلث پایین U صفر و قطر U برابر ۱
    for i in range(n):
        for j in range(n):
            if j > i:
                L[i][j] = Fraction(0)
            if j < i:
                U[i][j] = Fraction(0)
        U[i][i] = Fraction(1)

    steps: list[StepSnapshot] = []

    # گام ۰: معرفی شرط وجود تجزیه یکتا (غیرصفر بودن تمام کهادهای پیشرو)
    minor_str = r",\ \ ".join(
        rf"\det(A_{{{idx}}}) = {fmt_tex(m)}" for idx, m in enumerate(minors, start=1)
    )
    steps.append(
        StepSnapshot(
            phase="Initialization & Existence Check (Exact Fractions)",
            subtitle="All leading principal minors are non-zero => unique exact Crout LU exists",
            L=copy_matrix(L),
            U=copy_matrix(U),
            general_formula=r"$\mathrm{Condition:}\quad \det(A_k) = \prod_{i=1}^{k} l_{ii} \neq 0 \quad (\forall\, k = 1, \dots, n)$",
            symbolic_formula=rf"${minor_str}$",
            numeric_formula=r"$\mathrm{Structure:}\quad u_{ii} = 1,\ \ l_{ij} = 0\ (j>i),\ \ u_{ij} = 0\ (j<i)$",
        )
    )

    # فرمول‌های کلی روش کراوت برای نمایش ثابت در بالای کادر هر مرحله
    gen_L = r"$\mathrm{General\ (Column\ } k \mathrm{\ of\ } L\mathrm{):}\quad l_{ik} = a_{ik} - \sum_{s=1}^{k-1} l_{is}\, u_{sk} \quad (i = k,\dots,n)$"
    gen_U = r"$\mathrm{General\ (Row\ } k \mathrm{\ of\ } U\mathrm{):}\quad u_{kj} = \frac{1}{l_{kk}} \left( a_{kj} - \sum_{s=1}^{k-1} l_{ks}\, u_{sj} \right) \quad (j = k+1,\dots,n)$"

    for k in range(n):
        k1 = k + 1

        # --- بخش اول الگوی L-شکل: محاسبه ستون k از ماتریس L ---
        for i in range(k, n):
            i1 = i + 1
            s_val = sum((L[i][s] * U[s][k] for s in range(k)), Fraction(0))
            L[i][k] = A[i][k] - s_val

            # تعیین رنگ‌های هایلایت برای نمایش وابستگی درایه‌ها
            hl_A = {(i, k): "source"}
            hl_L = {(i, s): "row_L" for s in range(k)}
            hl_L[(i, k)] = "target"
            hl_U = {(s, k): "col_U" for s in range(k)}

            if k == 0:
                sym = rf"$l_{{{i1},{k1}}} = a_{{{i1},{k1}}} \quad (\mathrm{{empty\ sum}})$"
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

            steps.append(
                StepSnapshot(
                    phase=f"Iteration k = {k1}  |  Computing Column {k1} of L",
                    subtitle=f"Target entry: L({i1}, {k1})",
                    L=copy_matrix(L),
                    U=copy_matrix(U),
                    general_formula=gen_L,
                    symbolic_formula=sym,
                    numeric_formula=num,
                    hl_A=hl_A,
                    hl_L=hl_L,
                    hl_U=hl_U,
                )
            )

        # --- بخش دوم الگوی L-شکل: محاسبه سطر k از ماتریس U ---
        pivot = L[k][k]
        if pivot is None or pivot == 0:
            raise ZeroDivisionError(
                f"Pivot L({k1}, {k1}) is zero; Crout LU without pivoting is not possible."
            )

        for j in range(k + 1, n):
            j1 = j + 1
            s_val = sum((L[k][s] * U[s][j] for s in range(k)), Fraction(0))
            U[k][j] = (A[k][j] - s_val) / pivot

            hl_A = {(k, j): "source"}
            hl_L = {(k, s): "row_L" for s in range(k)}
            hl_L[(k, k)] = "pivot"
            hl_U = {(s, j): "col_U" for s in range(k)}
            hl_U[(k, j)] = "target"

            if k == 0:
                sym = rf"$u_{{{k1},{j1}}} = \frac{{a_{{{k1},{j1}}}}}{{l_{{{k1},{k1}}}}}$"
                num = rf"$u_{{{k1},{j1}}} = \frac{{{fmt_inline(A[k][j])}}}{{{fmt_inline(pivot)}}} = {fmt_tex(U[k][j])}$"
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
                num = rf"$u_{{{k1},{j1}}} = \frac{{1}}{{{fmt_inline(pivot)}}} \left( {fmt_tex(A[k][j])} - {wrap_num} \right) = {fmt_tex(U[k][j])}$"

            steps.append(
                StepSnapshot(
                    phase=f"Iteration k = {k1}  |  Computing Row {k1} of U",
                    subtitle=f"Target entry: U({k1}, {j1})  |  Pivot L({k1}, {k1}) = {fmt_inline(pivot)}",
                    L=copy_matrix(L),
                    U=copy_matrix(U),
                    general_formula=gen_U,
                    symbolic_formula=sym,
                    numeric_formula=num,
                    hl_A=hl_A,
                    hl_L=hl_L,
                    hl_U=hl_U,
                )
            )

    # گام پایانی: بررسی دقیق برابری A = LU و رابطه دترمینان با حاصل‌ضرب قطر اصلی L
    LU = matmul_exact(L, U)
    max_err = max(abs(A[i][j] - LU[i][j]) for i in range(n) for j in range(n))
    det_A = minors[-1]
    prod_L = Fraction(1)
    for i in range(n):
        assert L[i][i] is not None
        prod_L *= L[i][i]

    diag_terms = r" \cdot ".join(fmt_tex_factor(L[i][i]) for i in range(n))

    steps.append(
        StepSnapshot(
            phase="Factorization Complete & Exact Verification",
            subtitle="Exact rational arithmetic — zero rounding error",
            L=copy_matrix(L),
            U=copy_matrix(U),
            general_formula=r"$\mathrm{Result:}\quad A = L U \quad \mathrm{with}\quad u_{ii} = 1 \quad \mathrm{and}\quad \det(A) = \prod_{i=1}^{n} l_{ii}$",
            symbolic_formula=rf"$\det(A) = {diag_terms} = {fmt_tex(prod_L)} \quad (\mathrm{{exact:}}\ {fmt_tex(det_A)})$",
            numeric_formula=rf"$\mathrm{{Exact\ reconstruction\ error:}}\quad \|A - LU\|_\infty = {fmt_tex(max_err)}$",
            hl_L={(i, i): "pivot" for i in range(n)},
            hl_U={(i, i): "target" for i in range(n)},
        )
    )

    return steps


# =============================================================================
# ۴. لایه گرافیکی تعاملی + پخش خودکار + خروجی PDF و GIF
# =============================================================================

# پالت رنگ برای تفکیک نقش هر درایه در مراحل مختلف
ROLE_STYLE = {
    "default": ("#FFFFFF", "#CBD5E1", "#0F172A", "normal"),
    "unknown": ("#F1F5F9", "#CBD5E1", "#94A3B8", "normal"),
    "zero":    ("#F8FAFC", "#E2E8F0", "#94A3B8", "normal"),
    "target":  ("#BBF7D0", "#16A34A", "#14532D", "bold"),   # درایه هدف در حال محاسبه
    "source":  ("#BFDBFE", "#2563EB", "#1E3A8A", "bold"),   # درایه متناظر در ماتریس A
    "row_L":   ("#FDE68A", "#D97706", "#78350F", "bold"),   # سطر مورد استفاده از L
    "col_U":   ("#E9D5FF", "#9333EA", "#581C87", "bold"),   # ستون مورد استفاده از U
    "pivot":   ("#FECACA", "#DC2626", "#7F1D1D", "bold"),   # درایه محوری l_kk (مقسوم‌علیه)
}


class CroutVisualizer:
    """نمایشگر گرافیکی تعاملی برای آموزش مرحله‌به‌مرحله تجزیه LU به روش کراوت."""

    def __init__(
        self,
        A: list[list[Fraction]],
        minors: list[Fraction],
        low: int = -5,
        high: int = 5,
    ) -> None:
        self.n = len(A)
        self.low = low
        self.high = high
        self.A = A
        self.minors = minors
        self.steps = record_crout_steps(self.A, self.minors)
        self.idx = 0
        self.is_playing = False

        self._setup_figure()
        self._render()

    def _setup_figure(self) -> None:
        """چیدمان کامل پنجره، محورهای ماتریس‌ها، نوار پیشرفت، کادر فرمول و دکمه‌ها."""
        self.fig = plt.figure(figsize=(14.2, 8.8), facecolor="#F8FAFC")
        if self.fig.canvas.manager is not None:
            self.fig.canvas.manager.set_window_title(
                "Crout LU Decomposition Visualizer (u_ii = 1, Exact Fractions)"
            )

        gs = GridSpec(
            2, 5,
            figure=self.fig,
            height_ratios=[1.55, 1.0],
            width_ratios=[1.0, 0.13, 1.0, 0.13, 1.0],
            left=0.04, right=0.96, top=0.855, bottom=0.165,
            wspace=0.04, hspace=0.16,
        )

        self.ax_A = self.fig.add_subplot(gs[0, 0])
        self.ax_eq = self.fig.add_subplot(gs[0, 1])
        self.ax_L = self.fig.add_subplot(gs[0, 2])
        self.ax_mul = self.fig.add_subplot(gs[0, 3])
        self.ax_U = self.fig.add_subplot(gs[0, 4])
        self.ax_formula = self.fig.add_subplot(gs[1, :])

        # نمادهای ثابت مساوی و ضرب بین سه ماتریس
        for ax, sym in ((self.ax_eq, "="), (self.ax_mul, r"$\times$")):
            ax.axis("off")
            ax.text(0.5, 0.5, sym, ha="center", va="center", fontsize=22, color="#334155")

        # تیتر اصلی و زیرتیتر بالای صفحه
        self.title_txt = self.fig.text(
            0.5, 0.955, "", ha="center", va="center",
            fontsize=14, fontweight="bold", color="#0F172A",
        )
        self.subtitle_txt = self.fig.text(
            0.5, 0.915, "", ha="center", va="center",
            fontsize=10.5, color="#475569",
        )

        # نوار پیشرفت باریک زیر تیتر برای نمایش بصری موقعیت مرحله فعلی
        self.ax_prog = self.fig.add_axes([0.04, 0.882, 0.92, 0.010])
        self.ax_prog.set_xlim(0, 1)
        self.ax_prog.set_ylim(0, 1)
        self.ax_prog.axis("off")

        # نوار وضعیت پایین صفحه برای نمایش کلیدهای میانبر و پیام‌های سیستم
        self.default_status = (
            "Shortcuts:  ← / → (Step)   |   P (Play/Pause)   |   "
            "Home / End   |   R (New Random Matrix)"
        )
        self.status_txt = self.fig.text(
            0.5, 0.016, self.default_status,
            ha="center", va="center", fontsize=9.2, color="#64748B",
        )

        self._draw_legend()

        # تعریف دکمه‌های کنترلی در یک ردیف منظم و متقارن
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

        # تایمر پخش خودکار مراحل برای ارائه زنده
        self.timer = self.fig.canvas.new_timer(interval=1600)
        self.timer.add_callback(self._on_timer_tick)

        self.fig.canvas.mpl_connect("key_press_event", self._on_key)
        self.fig.canvas.mpl_connect("close_event", lambda _: self._stop_play())

    def _draw_legend(self) -> None:
        """رسم راهنمای رنگ‌ها جهت درک سریع نقش هر سلول در ماتریس‌ها."""
        ax_leg = self.fig.add_axes([0.04, 0.108, 0.92, 0.035])
        ax_leg.axis("off")
        ax_leg.set_xlim(0, 1)
        ax_leg.set_ylim(0, 1)

        items = [
            ("target", "Target entry"),
            ("source", "Source in A"),
            ("row_L", "Used row in L"),
            ("col_U", "Used col in U"),
            ("pivot", "Pivot l_kk (divisor)"),
        ]
        start_x = 0.08
        step_x = 0.175
        for idx, (role, label) in enumerate(items):
            x = start_x + idx * step_x
            fc, ec, _, _ = ROLE_STYLE[role]
            ax_leg.add_patch(
                Rectangle((x, 0.2), 0.022, 0.6, facecolor=fc, edgecolor=ec, linewidth=1.4)
            )
            ax_leg.text(x + 0.03, 0.5, label, va="center", ha="left", fontsize=9.2, color="#334155")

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
        M: MatrixF,
        title: str,
        highlights: dict[tuple[int, int], str],
    ) -> None:
        """رسم یک ماتریس همراه با کروشه‌های استاندارد، رنگ‌بندی و تنظیم هوشمند فونت."""
        ax.clear()
        ax.set_facecolor("#F8FAFC")
        n = len(M)
        ax.set_xlim(-0.22, n + 0.22)
        ax.set_ylim(-0.15, n + 0.35)
        ax.set_aspect("equal")
        ax.axis("off")

        ax.text(
            n / 2, n + 0.16, title, ha="center", va="center",
            fontsize=12, fontweight="bold", color="#1E293B",
        )

        base_font = max(7.5, min(13.0, 16.0 - n * 1.15))

        for i in range(n):
            for j in range(n):
                val = M[i][j]
                y = n - 1 - i

                # انتخاب استایل سلول بر اساس نقش آن در مرحله جاری
                if (i, j) in highlights:
                    role = highlights[(i, j)]
                elif val is None:
                    role = "unknown"
                elif val == 0:
                    role = "zero"
                else:
                    role = "default"

                fc, ec, tc, fw = ROLE_STYLE[role]
                lw = 2.2 if (i, j) in highlights else 0.9

                ax.add_patch(
                    Rectangle(
                        (j + 0.04, y + 0.04), 0.92, 0.92,
                        facecolor=fc, edgecolor=ec, linewidth=lw,
                    )
                )

                label, is_compact = fmt_cell(val)
                cell_font = base_font
                if is_compact:
                    cell_font = max(6.0, base_font - 3.5)
                elif val is not None and val.denominator != 1:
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
        """رسم کادر سه‌سطحی فرمول‌ها (فرمول کلی، بسط نمادین، محاسبه عددی دقیق)."""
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

        # کاهش خودکار اندازه فونت برای عبارات طولانی در ابعاد بزرگ‌تر
        def dyn_size(s: str, base: float) -> float:
            if len(s) > 190:
                return max(8.0, base - 4.0)
            if len(s) > 130:
                return max(9.0, base - 2.5)
            if len(s) > 95:
                return max(10.0, base - 1.5)
            return base

        ax.text(
            0.5, 0.79, step.general_formula,
            ha="center", va="center",
            fontsize=12.5, color="#0F172A",
        )
        ax.plot([0.05, 0.95], [0.59, 0.59], color="#E2E8F0", lw=1.0)
        ax.text(
            0.5, 0.43, step.symbolic_formula,
            ha="center", va="center",
            fontsize=dyn_size(step.symbolic_formula, 12.2), color="#1D4ED8",
        )
        ax.text(
            0.5, 0.17, step.numeric_formula,
            ha="center", va="center",
            fontsize=dyn_size(step.numeric_formula, 12.2), color="#15803D",
        )

    def _set_status(self, msg: str, color: str = "#64748B") -> None:
        """به‌روزرسانی متن و رنگ نوار وضعیت در پایین پنجره."""
        self.status_txt.set_text(msg)
        self.status_txt.set_color(color)
        self.fig.canvas.draw()
        self.fig.canvas.flush_events()

    def _set_controls_visible(self, visible: bool) -> None:
        """مخفی یا نمایان کردن دکمه‌ها و نوار وضعیت هنگام ذخیره تمیز PDF/GIF."""
        for ax_b in self.button_axes:
            ax_b.set_visible(visible)
        self.status_txt.set_visible(visible)

    def _render(self) -> None:
        """بازطراحی کامل صفحه بر اساس اسنپ‌شات مرحله جاری."""
        step = self.steps[self.idx]
        total = len(self.steps) - 1

        self.title_txt.set_text(f"Step {self.idx} / {total}  —  {step.phase}")
        self.subtitle_txt.set_text(step.subtitle)

        self._draw_progress_bar()
        self._draw_matrix(self.ax_A, self.A, "Matrix A", step.hl_A)
        self._draw_matrix(self.ax_L, step.L, "Matrix L", step.hl_L)
        self._draw_matrix(self.ax_U, step.U, r"Matrix U  ($u_{ii} = 1$)", step.hl_U)
        self._draw_formula_box(step)

        self.fig.canvas.draw_idle()

    def _stop_play(self) -> None:
        """توقف تایمر پخش خودکار و بازگرداندن ظاهر دکمه Play."""
        if self.is_playing:
            self.is_playing = False
            self.timer.stop()
            self.btn_play.label.set_text("▶  Play")
            self.fig.canvas.draw_idle()

    def _toggle_play(self) -> None:
        """شروع یا توقف پخش خودکار اسلایدها."""
        if self.is_playing:
            self._stop_play()
            self._set_status("Playback paused.", "#64748B")
            return

        # اگر در آخرین گام هستیم، پخش دوباره از گام صفر شروع می‌شود
        if self.idx >= len(self.steps) - 1:
            self.idx = 0
            self._render()

        self.is_playing = True
        self.btn_play.label.set_text("❚❚  Pause")
        self.timer.start()
        self._set_status("Playing step-by-step animation... Press P to pause.", "#0284C7")

    def _on_timer_tick(self) -> None:
        """حرکت خودکار به گام بعدی در هر تیک تایمر."""
        if not self.is_playing:
            return
        if self.idx < len(self.steps) - 1:
            self.idx += 1
            self._render()
        else:
            self._stop_play()
            self._set_status("Animation finished.", "#15803D")

    def _manual_move(self, delta: int) -> None:
        """جابه‌جایی دستی بین مراحل (با توقف خودکار پخش)."""
        self._stop_play()
        new_idx = max(0, min(len(self.steps) - 1, self.idx + delta))
        if new_idx != self.idx:
            self.idx = new_idx
            self._render()

    def _regenerate(self) -> None:
        """تولید ماتریس تصادفی جدید و بازسازی کامل تمام مراحل."""
        self._stop_play()
        self.A, self.minors = generate_valid_matrix(self.n, low=self.low, high=self.high)
        self.steps = record_crout_steps(self.A, self.minors)
        self.idx = 0
        self._render()
        print_matrix_summary(self.A, self.minors)
        self._set_status(
            "Generated a new random matrix with non-zero leading principal minors.",
            "#0F766E",
        )

    def _export_pdf(self) -> None:
        """ذخیره تمام مراحل تجزیه به صورت یک فایل PDF چندصفحه‌ای باکیفیت."""
        self._stop_play()
        ts = datetime.now().strftime("%H%M%S")
        filename = f"crout_lu_{self.n}x{self.n}_{ts}.pdf"
        self._set_status(f"Exporting {len(self.steps)} pages to {filename} ...", "#1D4ED8")

        saved_idx = self.idx
        try:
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
            self.idx = saved_idx
            self._set_controls_visible(True)
            self._render()

        self._set_status(status_msg, status_color)

    def _export_gif(self, frame_ms: int = 1800) -> None:
        """ذخیره تمام مراحل تجزیه به صورت یک فایل انیمیشن GIF."""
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
            self._set_controls_visible(False)
            for i in range(len(self.steps)):
                self.idx = i
                self._render()
                with io.BytesIO() as buf:
                    self.fig.savefig(
                        buf, format="png", dpi=130, facecolor=self.fig.get_facecolor()
                    )
                    buf.seek(0)
                    # کپی تصویر پیش از بسته شدن بافر حافظه
                    with Image.open(buf) as img:
                        frames.append(img.convert("RGB").copy())

            # تنظیم مکث طولانی‌تر روی اسلاید اول و اسلاید پایانی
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
            self.idx = saved_idx
            self._set_controls_visible(True)
            self._render()

        self._set_status(status_msg, status_color)

    def _on_key(self, event) -> None:
        """مدیریت کلیدهای میانبر صفحه کلید."""
        if event.key in ("right", " "):
            self._manual_move(+1)
        elif event.key == "left":
            self._manual_move(-1)
        elif event.key in ("p", "P"):
            self._toggle_play()
        elif event.key == "home":
            self._stop_play()
            self.idx = 0
            self._render()
        elif event.key == "end":
            self._stop_play()
            self.idx = len(self.steps) - 1
            self._render()
        elif event.key in ("r", "R"):
            self._regenerate()

    def show(self) -> None:
        """باز کردن پنجره نمایشگر گرافیکی."""
        plt.show()


# =============================================================================
# ۵. رابط خط فرمان (ورودی گرفتن از کاربر و چاپ خلاصه در ترمینال)
# =============================================================================

def prompt_matrix_size() -> int:
    """دریافت ایمن ابعاد ماتریس از کاربر با اعتبارسنجی."""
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
    """دریافت دستی درایه‌های ماتریس n×n از کاربر (پشتیبانی از اعداد صحیح و کسری)."""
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


def print_matrix_summary(A: list[list[Fraction]], minors: list[Fraction]) -> None:
    """چاپ خلاصه تمیز ماتریس A و مقادیر کهادهای پیشرو در ترمینال."""
    n = len(A)
    print("\n" + "=" * 56)
    print(f"Selected {n}x{n} Matrix A:")
    for row in A:
        formatted = "  ".join(f"{fmt_inline(val):>6}" for val in row)
        print(f"  | {formatted} |")

    print("\nLeading Principal Minors Check:")
    for idx, m in enumerate(minors, start=1):
        print(f"  det(A_{idx}) = {fmt_inline(m)}  != 0  [OK]")
    print("=" * 56)


def main() -> None:
    """نقطه ورود اصلی برنامه: انتخاب حالت تصادفی یا دستی و اجرای نمایشگر."""
    print("=== Crout LU Decomposition (u_ii = 1) — Exact Visualizer ===")
    n = prompt_matrix_size()

    while True:
        mode = input(
            "Select matrix source — [1] Random valid matrix (default), [2] Custom matrix: "
        ).strip()
        if mode in ("", "1"):
            A, minors = generate_valid_matrix(n, low=-5, high=5)
            break
        if mode == "2":
            A = prompt_custom_matrix(n)
            minors = leading_principal_minors(A)
            zero_indices = [idx for idx, m in enumerate(minors, start=1) if m == 0]
            if not zero_indices:
                break
            failed = ", ".join(f"det(A_{k}) = 0" for k in zero_indices)
            print(f"\n[INVALID] Matrix cannot undergo Crout LU without pivoting ({failed}).")
            print("Please enter another matrix or choose option [1] for a random valid matrix.\n")
        else:
            print("Invalid choice. Please enter 1 or 2.")

    print_matrix_summary(A, minors)
    print("Launching interactive visualizer window...")

    viz = CroutVisualizer(A=A, minors=minors, low=-5, high=5)
    viz.show()


if __name__ == "__main__":
    main()