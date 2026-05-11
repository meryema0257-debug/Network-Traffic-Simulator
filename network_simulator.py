#!/usr/bin/env python3
"""
Network Traffic and Delay Simulator — single-window GUI (no real sockets).

Code comments and symbols are English; all user-facing widget text is Turkish.
Includes safe Matplotlib probing with Tkinter/Text fallbacks on Windows/backend issues.
"""

from __future__ import annotations

import math
import random
import tkinter as tk
from tkinter import ttk, scrolledtext
from tkinter import messagebox


# -----------------------------------------------------------------------------
# Matplotlib lazy import gate (inspector-style safe backend)
# -----------------------------------------------------------------------------

_MPL_AXES_CLASSES: tuple[type, ...] | None = None


def _safe_import_matplotlib_pyplot_axes():
    """
    Attach Matplotlib TkAgg FigureCanvasTkAgg without crashing the whole app.
    Uses TkAgg and touches Figure construction early inside the guarded try-block.
    """
    global _MPL_AXES_CLASSES
    if _MPL_AXES_CLASSES is not None:
        return _MPL_AXES_CLASSES
    try:
        import matplotlib

        matplotlib.use("TkAgg", force=True)

        import matplotlib.pyplot as plt
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib.figure import Figure

        # Touch backend / figure creation paths early (fail fast inside try block).
        _ = Figure(figsize=(4, 2), dpi=100)
        _MPL_AXES_CLASSES = (FigureCanvasTkAgg, plt, Figure)
        return _MPL_AXES_CLASSES
    except BaseException:
        _MPL_AXES_CLASSES = ()
        return ()


class NetworkSimulatorApp(tk.Tk):
    WINDOW_TITLE = "Ağ Trafiği ve Gecikme Simülatörü"
    FONT_UI = ("Segoe UI", 10)
    FONT_HEAD = ("Segoe UI", 11, "bold")

    def __init__(self):
        super().__init__()
        self.title(self.WINDOW_TITLE)
        self.geometry("1160x720")
        self.minsize(980, 620)

        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "clam" in style.theme_names():
            style.theme_use("clam")

        self._mpl_handles: dict[str, tk.Widget | object] = {}
        self._linecoding_fallback_frame: ttk.LabelFrame | None = None
        self._lc_container: ttk.Frame | None = None
        self._mpl_hard_disabled = False

        self._build_form()
        self._build_results_pane()

    # ---------------------------------------------------------------------
    # UI construction
    # ---------------------------------------------------------------------

    def _build_form(self):
        left = ttk.Frame(self, padding=14)
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        hdr = ttk.Label(left, text="Parametreler", font=self.FONT_HEAD)
        hdr.pack(anchor=tk.W)

        self.vars = {
            "n_bits": tk.StringVar(value="8000"),
            "bitrate": tk.StringVar(value="800000"),
            "distance": tk.StringVar(value="1000"),
            "velocity": tk.StringVar(value="200000000"),
            "lambda_rate": tk.StringVar(value="2.5"),
            "bits": tk.StringVar(value="10110"),
        }
        self._poisson_slot_count = 400  # Fixed one-second bins for Poisson statistics

        fields = [
            ("Veri miktarı n (bit):", self.vars["n_bits"]),
            ("Veri iletim hızı R (bps):", self.vars["bitrate"]),
            ("Mesafe d (metre):", self.vars["distance"]),
            ("Yayılım hızı v (m/sn):", self.vars["velocity"]),
            "sep",
            ("Poisson: ortalama saniyede paket (λ):", self.vars["lambda_rate"]),
            "sep",
            ("Hat kodlaması — bit dizisi:", self.vars["bits"]),
        ]

        for row in fields:
            if row == "sep":
                ttk.Separator(left).pack(fill=tk.X, pady=8)
                continue
            lab, vr = row
            ttk.Label(left, text=lab, wraplength=300).pack(anchor=tk.W)
            entry = ttk.Entry(left, textvariable=vr, width=32)
            entry.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(left, text="Simüle Et", command=self._on_simulate).pack(
            fill=tk.X, pady=(12, 0)
        )

    def _build_results_pane(self):
        right_outer = ttk.Frame(self)
        right_outer.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH, padx=(0, 14), pady=14)

        self.results_nb = ttk.Notebook(right_outer)
        self.results_nb.pack(expand=True, fill=tk.BOTH)

        # Tab 1: summaries
        self.tab_summary = ttk.Frame(self.results_nb)
        self.results_nb.add(self.tab_summary, text="Özet ve Raporlar")
        self.summary_text = scrolledtext.ScrolledText(
            self.tab_summary,
            wrap=tk.WORD,
            font=("Consolas", 10),
            height=26,
            state="disabled",
        )
        self.summary_text.pack(fill=tk.BOTH, expand=True)

        # Tab 2: line coding (mpl or tk canvas fallback)
        self.tab_linecoding = ttk.Frame(self.results_nb)
        self.results_nb.add(self.tab_linecoding, text="Hat Kodlaması")

        lc_container = ttk.Frame(self.tab_linecoding)
        lc_container.pack(fill=tk.BOTH, expand=True)
        self._lc_container = lc_container

        mpl_import = _safe_import_matplotlib_pyplot_axes()
        if mpl_import:
            FigureCanvasTkAgg, plt_module, Figure = mpl_import
            figure = Figure(figsize=(8, 4.8), constrained_layout=True)
            ax_nrz = figure.add_subplot(2, 1, 1)
            ax_man = figure.add_subplot(2, 1, 2)

            mpl_canvas = FigureCanvasTkAgg(figure, lc_container)
            mpl_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            mpl_canvas.draw_idle()

            self._mpl_handles = {
                "FigureCanvasTkAgg": FigureCanvasTkAgg,
                "plt": plt_module,
                "Figure": Figure,
                "canvas": mpl_canvas,
                "fig": figure,
                "ax_nrz": ax_nrz,
                "ax_man": ax_man,
            }
            self.tab_linecoding_mpl_canvas = mpl_canvas
        else:
            self.tab_linecoding_mpl_canvas = None
            self._linecoding_fallback_frame = ttk.LabelFrame(
                lc_container,
                text="Matplotlib kullanılamadı — Canvas + metin görünümü (yedek)",
            )
            self._linecoding_fallback_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

            hdr = scrolledtext.ScrolledText(
                self._linecoding_fallback_frame,
                wrap=tk.NONE,
                font=("Consolas", 11),
                height=6,
            )
            hdr.pack(fill=tk.X)

            tk_canvas_outer = tk.Frame(self._linecoding_fallback_frame, bg="#1e1e1e")
            tk_canvas_outer.pack(fill=tk.BOTH, expand=True)
            tk_canvas_hdr = tk.Label(
                tk_canvas_outer,
                text="Dalga Şekilleri — Tk Canvas (yedek grafik görünüm)",
                fg="#cccccc",
                bg="#1e1e1e",
                anchor="w",
            )
            tk_canvas_hdr.pack(fill=tk.X, padx=6, pady=(4, 0))

            self.tk_line_canvas_nrz = tk.Canvas(
                tk_canvas_outer,
                bg="#252526",
                height=160,
                highlightthickness=0,
                bd=0,
            )
            self.tk_line_canvas_nrz.pack(fill=tk.X, padx=6)

            tk.Label(tk_canvas_outer, text="", bg="#1e1e1e", height=1).pack(fill=tk.X)

            self.tk_line_canvas_man = tk.Canvas(
                tk_canvas_outer,
                bg="#252526",
                height=160,
                highlightthickness=0,
                bd=0,
            )
            self.tk_line_canvas_man.pack(fill=tk.X, padx=6, pady=(0, 6))

            hdr.config(state="normal")
            hdr.insert(tk.END, _linecoding_banner_text_fallback())
            hdr.config(state="disabled")

            self._fallback_hdr = hdr


    # ---------------------------------------------------------------------
    # Event handlers & simulation
    # ---------------------------------------------------------------------

    def _on_simulate(self):
        try:
            summary_body, bits_clean, lambda_hat, nrz, manchester = (
                self._compute_and_format()
            )
        except ValueError as e:
            messagebox.showerror("Girdi hatası", str(e), parent=self)
            return
        except ZeroDivisionError:
            messagebox.showerror(
                "Hesaplama hatası", "Payda sıfır — R veya v değerini kontrol edin.", parent=self
            )
            return

        self._set_summary_text(summary_body)
        self._render_linecoding(bits_clean, nrz, manchester, lambda_hat)

    def _compute_and_format(self) -> tuple[str, str, float, list[int], list[int]]:
        n = _parse_positive_float(self.vars["n_bits"].get(), "n (bit)")
        R = _parse_positive_float(self.vars["bitrate"].get(), "R (bps)")
        d = _parse_positive_float(self.vars["distance"].get(), "d (metre)")
        v = _parse_positive_float(self.vars["velocity"].get(), "v (m/sn)")
        lam = _parse_positive_float(self.vars["lambda_rate"].get(), "λ")
        slots = self._poisson_slot_count

        random.seed()

        bits_raw = self.vars["bits"].get().strip()
        bits_clean = _normalize_bit_string(bits_raw)

        trans_delay = n / R
        prop_delay = d / v
        total_delay = trans_delay + prop_delay

        nrz = [1 if b == "1" else 0 for b in bits_clean]
        manchester = nrz  # same logical bits; Manchester encoding handles transitions in renderer

        poisson_block = _run_poisson_slot_simulation(lam, slots)

        summary = []
        summary.append("── Fiziksel katman gecikmeleri ──")
        summary.append(f"İletim gecikmesi (n/R):     {trans_delay:.6e} sn")
        summary.append(f"Yayılım gecikmesi (d/v):    {prop_delay:.6e} sn")
        summary.append(f"Toplam gecikme:             {total_delay:.6e} sn")
        summary.append("")
        summary.append("── Poisson trafik analizi ──")
        summary.extend(poisson_block.splitlines())
        summary.append("")
        summary.append("── Hat kodlaması (özet) ──")
        summary.append(f"Bit dizisi: {bits_clean}")
        summary.append(f"NRZ-L (ASCII):     {_ascii_nrz_l(bits_clean)}")
        summary.append(f"Manchester (ASCII): {_ascii_manchester(bits_clean)}")
        summary.append("")
        summary.append(
            "Not: NRZ-L için yüksek seviye '1', düşük seviye '0' kabul edilmiştir. "
            "Manchester (bu uygulama): her bit iki yarı periyot; '1' için ilk yarı düşük, "
            "ikinci yarı yüksek; '0' için tersi."
        )

        return "\n".join(summary), bits_clean, lam, nrz, manchester

    def _set_summary_text(self, text: str):
        self.summary_text.config(state="normal")
        self.summary_text.delete("1.0", tk.END)
        self.summary_text.insert(tk.END, text)
        self.summary_text.config(state="disabled")

    def _render_linecoding(
        self,
        bits_clean: str,
        nrz_levels: list[int],
        _manchester_bits: list[int],
        lambda_rate: float,
    ):
        """
        Try Matplotlib path; on any failure, fall back to Tk Canvas + ASCII text mode.
        """
        if self.tab_linecoding_mpl_canvas is not None and not self._mpl_hard_disabled:
            try:
                self._draw_linecoding_matplotlib(bits_clean, nrz_levels, lambda_rate)
                return
            except BaseException as exc:
                self._demote_matplotlib_widgets()
                self._ensure_tk_fallback_linecoding_widgets()
                self._install_linecoding_emergency_note(str(exc))
                self._draw_linecoding_tk_canvas(bits_clean, nrz_levels)
                return
        self._draw_linecoding_tk_canvas(bits_clean, nrz_levels)

    def _demote_matplotlib_widgets(self):
        """Hide broken Matplotlib widget so fallback UI can occupy the tab cleanly."""
        self._mpl_hard_disabled = True
        if self.tab_linecoding_mpl_canvas is None:
            return
        try:
            self.tab_linecoding_mpl_canvas.get_tk_widget().pack_forget()
        except tk.TclError:
            pass

    def _ensure_tk_fallback_linecoding_widgets(self):
        """Lazily build Tk canvases inside the Hat Kodlaması tab when needed."""
        if hasattr(self, "tk_line_canvas_nrz"):
            return
        mount = self._lc_container or self.tab_linecoding
        self._linecoding_fallback_frame = ttk.LabelFrame(
            mount,
            text="Matplotlib hatasına karşı Tk Canvas görünümü (yedek)",
        )
        self._linecoding_fallback_frame.pack(fill=tk.BOTH, expand=True)

        hdr = scrolledtext.ScrolledText(
            self._linecoding_fallback_frame,
            wrap=tk.NONE,
            font=("Consolas", 10),
            height=5,
        )
        hdr.pack(fill=tk.X)

        tk_outer = tk.Frame(self._linecoding_fallback_frame, bg="#1e1e1e")
        tk_outer.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            tk_outer,
            text="Dalga şekilleri — Tk Canvas",
            fg="#cccccc",
            bg="#1e1e1e",
            anchor="w",
        ).pack(fill=tk.X, padx=6, pady=(4, 0))

        self.tk_line_canvas_nrz = tk.Canvas(
            tk_outer, bg="#252526", height=160, highlightthickness=0, bd=0
        )
        self.tk_line_canvas_nrz.pack(fill=tk.X, padx=6)

        tk.Label(tk_outer, text="", bg="#1e1e1e", height=1).pack(fill=tk.X)

        self.tk_line_canvas_man = tk.Canvas(
            tk_outer, bg="#252526", height=160, highlightthickness=0, bd=0
        )
        self.tk_line_canvas_man.pack(fill=tk.X, padx=6, pady=(0, 6))

        self._fallback_hdr = hdr
        hdr.config(state="normal")
        hdr.insert(tk.END, _linecoding_banner_text_fallback())
        hdr.config(state="disabled")

    def _draw_linecoding_matplotlib(
        self, bits_clean: str, nrz_levels: list[int], lambda_rate: float
    ):
        ax_nrz = self._mpl_handles["ax_nrz"]
        ax_man = self._mpl_handles["ax_man"]
        fig = self._mpl_handles["fig"]
        canvas = self._mpl_handles["canvas"]

        ax_nrz.clear()
        ax_man.clear()

        nbits = len(bits_clean)
        if nbits == 0:
            ax_nrz.text(0.5, 0.5, "Boş bit dizisi", ha="center", va="center")
            ax_man.text(0.5, 0.5, "Boş bit dizisi", ha="center", va="center")
            canvas.draw_idle()
            return

        # NRZ-L: 1 -> +1, 0 -> -1 for whole bit period (explicit XY handles vertical jumps)
        t_nrz, y_nrz = _nrz_l_signal_xy(nrz_levels, bit_period=1.0)
        ax_nrz.plot(t_nrz, y_nrz, color="#1f77b4", linewidth=1.8)
        ax_nrz.set_title("NRZ-L (1 = yüksek, 0 = düşük)")
        ax_nrz.set_ylabel("Seviye")
        ax_nrz.set_xlim(0, nbits)
        ax_nrz.set_ylim(-1.4, 1.4)
        ax_nrz.set_yticks([-1, 1])
        ax_nrz.set_yticklabels(["0 (düşük)", "1 (yüksek)"])
        ax_nrz.grid(True, axis="x", linestyle=":", alpha=0.6)
        for k in range(1, nbits):
            ax_nrz.axvline(k, color="#cccccc", linestyle=":", linewidth=0.8)
        for k, ch in enumerate(bits_clean):
            ax_nrz.text(k + 0.5, 1.25, ch, ha="center", va="bottom", fontsize=10)

        # Manchester: two half-bit levels per bit
        t_man, y_man = _manchester_signal(bits_clean, bit_period=1.0)
        ax_man.plot(t_man, y_man, color="#d62728", linewidth=1.8)
        ax_man.set_title("Manchester (bit ortasında geçiş)")
        ax_man.set_xlabel("Bit süresi (birim)")
        ax_man.set_ylabel("Seviye")
        ax_man.set_xlim(0, nbits)
        ax_man.set_ylim(-1.4, 1.4)
        ax_man.set_yticks([-1, 1])
        ax_man.set_yticklabels(["Düşük", "Yüksek"])
        ax_man.grid(True, axis="x", linestyle=":", alpha=0.6)
        for k in range(1, nbits):
            ax_man.axvline(k, color="#cccccc", linestyle=":", linewidth=0.8)
        for k, ch in enumerate(bits_clean):
            ax_man.text(k + 0.5, 1.25, ch, ha="center", va="bottom", fontsize=10)

        fig.suptitle(f"λ = {lambda_rate:.4f} paket/sn (referans etiket)", fontsize=10)
        canvas.draw_idle()

    def _draw_linecoding_tk_canvas(self, bits_clean: str, nrz_levels: list[int]):
        self._ensure_tk_fallback_linecoding_widgets()
        if not hasattr(self, "tk_line_canvas_nrz"):
            return
        self._render_signal_on_tk_canvas(self.tk_line_canvas_nrz, bits_clean, nrz_levels, "NRZ-L")
        self._render_manchester_on_tk_canvas(self.tk_line_canvas_man, bits_clean)

    def _render_signal_on_tk_canvas(
        self, canvas: tk.Canvas, bits_clean: str, nrz_levels: list[int], title: str
    ):
        canvas.delete("all")
        w = max(canvas.winfo_width(), 600)
        h = max(canvas.winfo_height(), 150)
        canvas.config(width=w, height=h)

        margin_l, margin_r, margin_t, margin_b = 64, 16, 28, 28
        plot_w = w - margin_l - margin_r
        plot_h = h - margin_t - margin_b
        nbits = len(bits_clean)
        if nbits == 0:
            canvas.create_text(
                w // 2,
                h // 2,
                text="Boş bit dizisi",
                fill="#cccccc",
                font=("Segoe UI", 11),
            )
            return

        bit_w = plot_w / nbits
        y_hi = margin_t + plot_h * 0.25
        y_lo = margin_t + plot_h * 0.75

        canvas.create_text(
            8,
            margin_t // 2,
            text=title,
            fill="#9cdcfe",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
        )

        # baseline
        canvas.create_line(
            margin_l, y_hi, margin_l + plot_w, y_hi, fill="#3f3f46", width=1
        )
        canvas.create_line(
            margin_l, y_lo, margin_l + plot_w, y_lo, fill="#3f3f46", width=1
        )

        def y_for_level(level_one: int) -> float:
            return y_hi if level_one == 1 else y_lo

        x0 = margin_l
        for i, lvl in enumerate(nrz_levels):
            x1 = margin_l + (i + 1) * bit_w
            y = y_for_level(lvl)
            canvas.create_rectangle(
                x0, y - 2, x1, y + 2, outline="#4fc3f7", fill="#4fc3f7", width=0
            )
            canvas.create_text(
                (x0 + x1) / 2,
                h - margin_b // 2,
                text=bits_clean[i],
                fill="#e0e0e0",
                font=("Consolas", 11, "bold"),
            )
            x0 = x1

    def _render_manchester_on_tk_canvas(self, canvas: tk.Canvas, bits_clean: str):
        canvas.delete("all")
        w = max(canvas.winfo_width(), 600)
        h = max(canvas.winfo_height(), 150)
        canvas.config(width=w, height=h)

        margin_l, margin_r, margin_t, margin_b = 64, 16, 28, 28
        plot_w = w - margin_l - margin_r
        plot_h = h - margin_t - margin_b
        nbits = len(bits_clean)
        if nbits == 0:
            canvas.create_text(
                w // 2,
                h // 2,
                text="Boş bit dizisi",
                fill="#cccccc",
                font=("Segoe UI", 11),
            )
            return

        bit_w = plot_w / nbits
        y_hi = margin_t + plot_h * 0.25
        y_lo = margin_t + plot_h * 0.75

        canvas.create_text(
            8,
            margin_t // 2,
            text="Manchester",
            fill="#f48fb1",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
        )

        for i, ch in enumerate(bits_clean):
            x_l = margin_l + i * bit_w
            x_m = margin_l + (i + 0.5) * bit_w
            x_r = margin_l + (i + 1) * bit_w
            if ch == "1":
                pts = (x_l, y_lo, x_m, y_lo, x_m, y_hi, x_r, y_hi)
            else:
                pts = (x_l, y_hi, x_m, y_hi, x_m, y_lo, x_r, y_lo)
            canvas.create_line(*pts, fill="#ffa726", width=3, capstyle=tk.ROUND)

            canvas.create_text(
                (x_l + x_r) / 2,
                h - margin_b // 2,
                text=ch,
                fill="#e0e0e0",
                font=("Consolas", 11, "bold"),
            )

    def _install_linecoding_emergency_note(self, err_text: str):
        """Show a concise note when Matplotlib plotting fails mid-run."""
        if self._linecoding_fallback_frame is None:
            return
        if not hasattr(self, "_fallback_hdr"):
            return
        box = self._fallback_hdr
        msg = (
            "\n\n── Matplotlib çizim sırasında hata (yedek moda geçildi) ──\n"
            f"Hata özeti: {err_text}"
        )
        box.config(state="normal")
        if "── Matplotlib çizim sırasında hata" not in box.get("1.0", tk.END):
            box.insert(tk.END, msg)
        box.config(state="disabled")


# -----------------------------------------------------------------------------
# Line coding helpers
# -----------------------------------------------------------------------------


def _linecoding_banner_text_fallback() -> str:
    return (
        "Bu panelde Matplotlib kurulu değil veya yüklenemedi.\n"
        "Dalga şekilleri Tkinter Canvas ile çizilir; özet sekmesinde ASCII örnekleri de yer alır.\n"
    )


def _normalize_bit_string(s: str) -> str:
    cleaned = "".join(ch for ch in s if ch in "01")
    if not cleaned:
        raise ValueError("Bit dizisi yalnızca 0 ve 1 içermelidir (en az bir bit girin).")
    return cleaned


def _ascii_nrz_l(bits: str) -> str:
    # Visual block as |‾|_|... with high/low symbols
    segs = []
    for ch in bits:
        segs.append("‾" if ch == "1" else "_")
    inner = "|".join(segs)
    return "|" + inner + "|"


def _ascii_manchester(bits: str) -> str:
    r"""
    Rough per-bit two-half sketch using slashes for mid-bit transition direction.
    1: low-high -> \/ shape approximated as '‾/_' halves in text columns
    """
    cols = []
    for ch in bits:
        if ch == "1":
            cols.append("‾/_")  # first half low '_', second high '‾' condensed
        else:
            cols.append("_/‾")
    return "  ".join(cols)


def _nrz_l_signal_xy(level_bits: list[int], bit_period: float = 1.0):
    """Piecewise constant NRZ-L in [-1, +1]; duplicate times encode vertical jumps."""
    if not level_bits:
        return [], []

    out_t: list[float] = []
    out_y: list[float] = []
    prev_level = None

    for i, bit_val in enumerate(level_bits):
        start = i * bit_period
        end = (i + 1) * bit_period
        v = 1.0 if bit_val else -1.0

        if prev_level is None:
            out_t.extend([start, end])
            out_y.extend([v, v])
        else:
            if abs(prev_level - v) > 1e-12:
                out_t.extend([start, start, end])
                out_y.extend([prev_level, v, v])
            else:
                out_t.append(end)
                out_y.append(v)

        prev_level = v

    return out_t, out_y


def _manchester_signal(bits: str, bit_period: float = 1.0):
    """Piecewise-constant Manchester (IEEE-style two half-bit levels) with mid-bit corners."""
    if not bits:
        return [], []

    segments: list[tuple[float, float, float]] = []
    for i, ch in enumerate(bits):
        base = float(i * bit_period)
        mid = base + float(bit_period) / 2.0
        end = base + float(bit_period)
        if ch == "1":
            segments.append((base, mid, -1.0))
            segments.append((mid, end, 1.0))
        else:
            segments.append((base, mid, 1.0))
            segments.append((mid, end, -1.0))

    out_t: list[float] = []
    out_y: list[float] = []
    prev_level: float | None = None

    for t_start, t_end, level_here in segments:
        if prev_level is None:
            out_t.extend([t_start, t_end])
            out_y.extend([level_here, level_here])
        elif abs(prev_level - level_here) > 1e-12:
            out_t.extend([t_start, t_start, t_end])
            out_y.extend([prev_level, level_here, level_here])
        else:
            out_t.append(t_end)
            out_y.append(level_here)
        prev_level = level_here

    return out_t, out_y


# -----------------------------------------------------------------------------
# Parsing & Poisson helpers
# -----------------------------------------------------------------------------


def _parse_positive_float(text: str, label: str) -> float:
    s = text.strip().replace(",", ".")
    try:
        v = float(s)
    except ValueError as exc:
        raise ValueError(f"{label}: geçerli bir pozitif sayı girilmelidir.") from exc
    if v <= 0:
        raise ValueError(f"{label}: sıfırdan büyük bir değer girilmelidir.")
    return v


def poisson_pmf(k: int, lam: float) -> float:
    """P(X=k) = (lambda^k / k!) * exp(-lambda)"""
    return (lam ** k / math.factorial(k)) * math.exp(-lam)


def sample_poisson_knuth(lam: float) -> int:
    """Knuth method for Poisson(lam); stable for moderate lambda."""
    if lam <= 0:
        raise ValueError("Lambda must be positive.")
    lam = float(lam)
    L = math.exp(-lam)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= random.random()
        if p <= L:
            return k - 1


def _simulate_poisson_arrival_instants(rate_per_sec: float, horizon_sec: float, limit: int) -> list[float]:
    """
    Homogeneous Poisson process via IID exponential gaps (mean seconds = 1/rate_per_sec).

    Generates absolute arrival times in seconds on [0, horizon_sec).

    Arguments:
      rate_per_sec: Average arrival rate λ (packets / second).

      horizon_sec: Stop after this simulated wall-clock span.

      limit: Bound the number of generated arrivals (safeguard for huge λ·T products).
    """
    arrivals: list[float] = []
    rate_per_sec = float(rate_per_sec)
    horizon_sec = float(horizon_sec)
    cur = 0.0
    while len(arrivals) < limit and cur < horizon_sec:
        gap = -math.log(max(random.random(), 1e-300)) / rate_per_sec
        cur += gap
        if cur < horizon_sec:
            arrivals.append(cur)
        else:
            break
    return arrivals


def _run_poisson_slot_simulation(lam_per_sec: float, num_slots: int) -> str:
    """
    For each 1-second slot, draw counts ~ Poisson(lam_per_sec).
    Dispersion index = Var(counts)/Mean(counts) should be ~1 for Poisson.
    """
    counts = [sample_poisson_knuth(lam_per_sec) for _ in range(num_slots)]
    mean_hat = sum(counts) / len(counts)

    centered = [(c - mean_hat) ** 2 for c in counts]
    var_hat = sum(centered) / (len(centered) - 1) if len(centered) > 1 else 0.0

    dispersion = var_hat / mean_hat if mean_hat > 0 else float("nan")

    k_peak = max(counts) if counts else 0
    k_max_show = min(8, max(5, k_peak))
    lines = []

    horizon = float(min(max(num_slots, 1), 600))
    arrival_instants = _simulate_poisson_arrival_instants(
        lam_per_sec, horizon_sec=horizon, limit=min(2500, int(horizon * lam_per_sec * 10) + 50)
    )
    preview = arrival_instants[:18]

    lines.append(
        f"Simülasyon: {num_slots} adet 1 saniyelik dilim, her dilimdeki paket sayısı ~ Poisson(λ), λ={lam_per_sec:.6g}"
    )
    lines.append(f"Örneklem ortalaması (sayım/dilim): {mean_hat:.6g}")
    lines.append(f"Örneklem varyansı (sayım/dilim):   {var_hat:.6g}")
    lines.append(f"Dağılım indeksi (Varyans/Ortalama): {dispersion:.6g}")
    if not math.isnan(dispersion):
        if abs(dispersion - 1.0) <= 0.25:
            verdict = "Poisson sayım verisine oldukça uygun (indeks ≈ 1)."
        elif abs(dispersion - 1.0) <= 0.6:
            verdict = "Poisson ile uyumlu olabilir; daha uzun simülasyon indeksi 1'e yaklaştırır."
        else:
            verdict = (
                "İndeks 1'den uzak — bu kısa örneklemde normal; dilim sayısını artırmayı deneyin."
            )
    else:
        verdict = "Ortalama sıfıra yakın — λ veya dilim sayısını artırın."
    lines.append(f"Yorum: {verdict}")
    lines.append("")
    lines.append(
        f"Dilim süresinin yanı sıra λ hızında Poisson süreç: üstel aralıklar (ortalama süre ≈ "
        f"1/λ saniye), {horizon:.0f} saniyeye kadar rastgele varış zamanları üretildi."
    )
    if preview:
        lines.append(f"Örnek: ilk varış zamanları (saniye): {', '.join(f'{t:.6f}' for t in preview)} …")
        if len(arrival_instants) > len(preview):
            lines.append(f"  (tam {len(arrival_instants)} paket üretildi, sonu kesildi.)")
    else:
        lines.append("Uyarı: üretilen varış listesi boş — λ çok küçük veya sınır kısıtı sıkıştırılmış olabilir.")
    lines.append("")
    lines.append("Teorik olasılıklar (karşılaştırma): P(X=k) formülü λ ile")
    for k in range(0, k_max_show + 1):
        lines.append(f"  P(X={k}) = {poisson_pmf(k, lam_per_sec):.6f}")
    return "\n".join(lines)


def main():
    app = NetworkSimulatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
