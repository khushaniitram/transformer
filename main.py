import tkinter as tk
from tkinter import ttk, font as tkfont
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.colors import to_rgb, to_rgba
from design_calculations import TransformerDesignView
from copilot_panel import CopilotPanel
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
import math
import matplotlib.patches as patches
import matplotlib.lines as mlines

# ── Colour Palettes ───────────────────────────────────────────────────────────
LIGHT_THEME = {
    "name": "light",
    "BG": "#ffffff",
    "PANEL_BG": "#f8f9fa",
    "BORDER": "#dee2e6",
    "ACCENT": "#1a73e8",
    "ACCENT_DARK": "#1557b0",
    "TEXT": "#212529",
    "MUTED": "#6c757d",
    "RESULT_BG": "#e8f0fe",
    "RESULT_FG": "#1a73e8",
    "BTN_FG": "#ffffff",
    "ENTRY_BG": "#ffffff",
    "HEADER_BG": "#1a73e8",
    "TREE_HEAD_BG": "#e9ecef"
}

DARK_THEME = {
    "name": "dark",
    "BG": "#0f172a",
    "PANEL_BG": "#1e293b",
    "BORDER": "#334155",
    "ACCENT": "#3b82f6",
    "ACCENT_DARK": "#2563eb",
    "TEXT": "#f8fafc",
    "MUTED": "#94a3b8",
    "RESULT_BG": "#1e1b4b",
    "RESULT_FG": "#818cf8",
    "BTN_FG": "#ffffff",
    "ENTRY_BG": "#0f172a",
    "HEADER_BG": "#1e1b4b",
    "TREE_HEAD_BG": "#334155"
}

# ── Helpers ───────────────────────────────────────────────────────────────────
def linspace(start, stop, n):
    return np.linspace(start, stop, n)


def generate_data(graph, kva, hv, lv, freq, Bm, J, k):
    """Return (x_array, y_array) using real engineering relations."""
    if graph == "Core Area vs Flux Density":
        x = linspace(0.5, 2.5, 200)
        y = kva * 1000 / (4.44 * freq * x * k * 100)
        return x, y, "Flux Density  Bm (T)", "Core Area  Ac (m²)"

    elif graph == "Copper Loss vs Current Density":
        x = linspace(0.5, 6.0, 200)
        y = kva * x**2 * 0.015
        return x, y, "Current Density  J (A/mm²)", "Copper Loss (W)"

    elif graph == "Turns vs Voltage":
        x = linspace(100, 50000, 200)
        Ac = k * math.sqrt(kva * 1000 / (4.44 * freq * Bm * k * 100))
        y = x / (4.44 * freq * Bm * Ac)
        return x, y, "Phase Voltage (V)", "Number of Turns"

    else:  # Copper Weight vs kVA
        x = linspace(10, 5000, 200)
        y = 0.6 * x**1.3 * 0.001
        return x, y, "Power Rating (kVA)", "Copper Weight (kg)"


# ── Main Application ──────────────────────────────────────────────────────────
class TransformerApp(tk.Tk):

    GRAPH_OPTIONS = [
        "Core Area vs Flux Density",
        "Copper Loss vs Current Density",
        "Turns vs Voltage",
        "Copper Weight vs kVA",
    ]

    MODEL_PART_OPTIONS = [
        "Full Model",
        "Core",
        "LV Winding",
        "HV Winding",
        "LV + HV Coils",
        "Tank",
        "Bushings",
    ]

    def __init__(self):
        super().__init__()
        self.title("Transformer Design Calculator")
        self.state("zoomed")
        
        # Initialize active theme and previous theme
        self.theme = LIGHT_THEME
        self.prev_theme = LIGHT_THEME
        
        self.configure(bg=self.theme["BG"])
        self.resizable(True, True)
        self._calc_after_id = None
        self._model_zoom = 1.0
        self._model_focus = "Full Model"
        self._last_3d_design = None
        self._model_artists = []

        # hover state
        self._cur_x      = np.array([])
        self._cur_y      = np.array([])
        self._cur_xlabel = ""
        self._cur_ylabel = ""
        self._hover_annot   = None
        self._hover_dot     = None
        self._hover_vline   = None
        self._hover_hline   = None

        self._build_styles()
        self._build_header()
        self._build_body()
        self._on_calculate()  # initial calculation with defaults

    # ── Styles ────────────────────────────────────────────────────────────────
    def _build_styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TFrame",        background=self.theme["BG"])
        s.configure("Panel.TFrame",  background=self.theme["PANEL_BG"])
        s.configure("TLabel",        background=self.theme["BG"], foreground=self.theme["TEXT"],
                    font=("Segoe UI", 10))
        s.configure("Panel.TLabel",  background=self.theme["PANEL_BG"], foreground=self.theme["TEXT"],
                    font=("Segoe UI", 10))
        s.configure("Small.TLabel",  background=self.theme["PANEL_BG"], foreground=self.theme["MUTED"],
                    font=("Segoe UI", 8))
        s.configure("Section.TLabel",background=self.theme["PANEL_BG"], foreground=self.theme["MUTED"],
                    font=("Segoe UI", 8, "bold"))
        s.configure("TEntry",        fieldbackground=self.theme["ENTRY_BG"], foreground=self.theme["TEXT"],
                    bordercolor=self.theme["BORDER"], lightcolor=self.theme["BORDER"], darkcolor=self.theme["BORDER"],
                    font=("Consolas", 10), padding=5)
        s.map("TEntry",
              fieldbackground=[("focus", self.theme["ENTRY_BG"])],
              bordercolor     =[("focus", self.theme["ACCENT"])])
        s.configure("TCombobox",     fieldbackground=self.theme["ENTRY_BG"], foreground=self.theme["TEXT"],
                    selectbackground=self.theme["ACCENT"], font=("Segoe UI", 10), padding=4)
        s.configure("Accent.TButton",background=self.theme["ACCENT"], foreground=self.theme["BTN_FG"],
                    font=("Segoe UI", 10, "bold"), padding=10, borderwidth=0,
                    relief="flat")
        s.map("Accent.TButton",
              background=[("active", self.theme["ACCENT_DARK"]), ("pressed", self.theme["ACCENT_DARK"])])
        s.configure("Result.TFrame", background=self.theme["RESULT_BG"],
                    relief="flat", borderwidth=1)
        s.configure("ResultVal.TLabel", background=self.theme["RESULT_BG"],
                    foreground=self.theme["RESULT_FG"], font=("Consolas", 12, "bold"))
        s.configure("ResultLbl.TLabel", background=self.theme["RESULT_BG"],
                    foreground=self.theme["MUTED"], font=("Segoe UI", 8))
        s.configure("ResultUnit.TLabel",background=self.theme["RESULT_BG"],
                    foreground=self.theme["MUTED"], font=("Segoe UI", 8))
        s.configure("TScale", background=self.theme["PANEL_BG"], troughcolor=self.theme["BORDER"],
                    sliderlength=18, sliderrelief="flat")
        s.configure("Treeview", background=self.theme["ENTRY_BG"], fieldbackground=self.theme["ENTRY_BG"],
                    foreground=self.theme["TEXT"], font=("Segoe UI", 9), rowheight=24)
        s.configure("Treeview.Heading", background=self.theme["TREE_HEAD_BG"], foreground=self.theme["TEXT"],
                    font=("Segoe UI", 9, "bold"))
        s.map("Treeview", background=[("selected", self.theme["RESULT_BG"])],
              foreground=[("selected", self.theme["RESULT_FG"])])
        s.configure("TNotebook", background=self.theme["BG"])
        s.configure("TNotebook.Tab", background=self.theme["PANEL_BG"], foreground=self.theme["TEXT"],
                    bordercolor=self.theme["BORDER"], font=("Segoe UI", 9))
        s.map("TNotebook.Tab",
              background=[("selected", self.theme["BG"])],
              foreground=[("selected", self.theme["ACCENT"])])

    def _toggle_theme(self):
        if self.theme["name"] == "light":
            self.prev_theme = self.theme
            self.theme = DARK_THEME
            self.theme_btn.config(text="☀️  Light Mode")
        else:
            self.prev_theme = self.theme
            self.theme = LIGHT_THEME
            self.theme_btn.config(text="🌙  Dark Mode")

        self._build_styles()
        if hasattr(self, "design_view"):
            self.design_view.refresh_theme(self.theme)
        if hasattr(self, "copilot_panel"):
            self.copilot_panel.refresh_theme(self.theme)
        if hasattr(self, "copilot_tab"):
            self.copilot_tab.configure(bg=self.theme["ACCENT"], activebackground=self.theme["ACCENT_DARK"])
        if hasattr(self, "copilot_header_btn"):
            self.copilot_header_btn.configure(bg=self.theme["ACCENT"], activebackground=self.theme["ACCENT_DARK"])
        self._update_widget_colors(self)
        self.configure(bg=self.theme["BG"])
        self._on_calculate()

    def _update_widget_colors(self, widget):
        w_class = widget.winfo_class()
        try:
            if w_class == "Frame":
                cur_bg = widget.cget("bg")
                if cur_bg == self.prev_theme["RESULT_BG"]:
                    widget.configure(bg=self.theme["RESULT_BG"])
                elif cur_bg == self.prev_theme["HEADER_BG"]:
                    widget.configure(bg=self.theme["HEADER_BG"])
                elif cur_bg == self.prev_theme["PANEL_BG"]:
                    widget.configure(bg=self.theme["PANEL_BG"])
                elif cur_bg == self.prev_theme["BORDER"]:
                    widget.configure(bg=self.theme["BORDER"])
                else:
                    widget.configure(bg=self.theme["BG"])
            elif w_class == "Label":
                cur_bg = widget.cget("bg")
                cur_fg = widget.cget("fg")
                if cur_bg == self.prev_theme["HEADER_BG"]:
                    widget.configure(bg=self.theme["HEADER_BG"], fg="white")
                elif cur_bg == self.prev_theme["RESULT_BG"]:
                    if cur_fg == self.prev_theme["RESULT_FG"]:
                        widget.configure(bg=self.theme["RESULT_BG"], fg=self.theme["RESULT_FG"])
                    else:
                        widget.configure(bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"])
                elif cur_bg == self.prev_theme["PANEL_BG"]:
                    if cur_fg == self.prev_theme["ACCENT"]:
                        widget.configure(bg=self.theme["PANEL_BG"], fg=self.theme["ACCENT"])
                    elif cur_fg == self.prev_theme["MUTED"]:
                        widget.configure(bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"])
                    else:
                        widget.configure(bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"])
                else:
                    if cur_fg == self.prev_theme["MUTED"]:
                        widget.configure(bg=self.theme["BG"], fg=self.theme["MUTED"])
                    else:
                        widget.configure(bg=self.theme["BG"], fg=self.theme["TEXT"])
            elif w_class == "Radiobutton":
                widget.configure(bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
                                 selectcolor=self.theme["PANEL_BG"],
                                 activebackground=self.theme["PANEL_BG"])
            elif w_class == "Button":
                cur_bg = widget.cget("bg")
                if cur_bg == self.prev_theme["ACCENT"]:
                    widget.configure(bg=self.theme["ACCENT"], fg=self.theme["BTN_FG"],
                                     activebackground=self.theme["ACCENT_DARK"])
                elif cur_bg == self.prev_theme["HEADER_BG"]:
                    widget.configure(bg=self.theme["HEADER_BG"])
                else:
                    widget.configure(bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"])
            elif w_class == "Canvas":
                widget.configure(bg=self.theme["PANEL_BG"])
        except Exception:
            pass

        for child in widget.winfo_children():
            self._update_widget_colors(child)

    # ── Header ────────────────────────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self, bg=self.theme["HEADER_BG"], height=54)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)
        
        tk.Label(hdr, text="Transformer Design Calculator",
                 bg=self.theme["HEADER_BG"], fg="white",
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=20,
                                                      pady=12)

        # Theme Button
        self.theme_btn = tk.Button(hdr, text="🌙  Dark Mode",
                                   bg=self.theme["ACCENT"], fg="white",
                                   font=("Segoe UI", 9, "bold"),
                                   relief="flat", bd=0, padx=12, pady=6,
                                   cursor="hand2",
                                   command=self._toggle_theme)
        self.theme_btn.pack(side="right", padx=20, pady=12)

        # Copilot Toggle Button in header
        self.copilot_header_btn = tk.Button(
            hdr, text="🤖 Copilot ▶",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=12, pady=6,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self._toggle_copilot
        )
        self.copilot_header_btn.pack(side="right", padx=(0, 4), pady=12)

    def _toggle_copilot(self):
        if hasattr(self, "copilot_panel"):
            self.copilot_panel.toggle_panel()
            # Update header button arrow direction
            if hasattr(self, "copilot_header_btn"):
                if self.copilot_panel.is_open:
                    self.copilot_header_btn.configure(text="🤖 Copilot ▶")
                else:
                    self.copilot_header_btn.configure(text="🤖 Copilot ◀")

    # ── Body ──────────────────────────────────────────────────────────────────
    def _build_body(self):
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)

        self._build_left_panel(body)
        self._build_copilot_panel(body)
        self._build_right_panel(body)

    def _build_copilot_panel(self, parent):
        # Outward-pointing arrow tab shown ONLY when copilot is closed (not packed initially)
        self.copilot_tab = tk.Button(
            parent, text="◀",
            bg=self.theme["ACCENT"], fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat", bd=0, padx=6, pady=12,
            cursor="hand2",
            activebackground=self.theme["ACCENT_DARK"],
            activeforeground="white",
            command=self._toggle_copilot
        )
        # copilot_tab is NOT packed here — it only appears when the panel is closed
        self.copilot_panel = CopilotPanel(parent, self, self.theme)
        self.copilot_panel.pack(side="right", fill="y", padx=(1, 0))

    # ── Left panel ────────────────────────────────────────────────────────────
    def _build_left_panel(self, parent):
        container = tk.Frame(parent, bg=self.theme["PANEL_BG"], width=320)
        container.pack(side="left", fill="y")
        container.pack_propagate(False)

        sep = tk.Frame(parent, bg=self.theme["BORDER"], width=1)
        sep.pack(side="left", fill="y")

        canvas = tk.Canvas(container, bg=self.theme["PANEL_BG"], highlightthickness=0,
                           bd=0)
        sb = ttk.Scrollbar(container, orient="vertical",
                            command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=self.theme["PANEL_BG"])
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _on_configure(e):
            canvas.itemconfig(win_id, height=max(canvas.winfo_height(), inner.winfo_reqheight()))
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win_id, width=canvas.winfo_width())

        inner.bind("<Configure>", _on_configure)
        def _resize_inner(e):
            canvas.itemconfig(win_id, width=e.width,
                              height=max(e.height, inner.winfo_reqheight()))
            canvas.configure(scrollregion=canvas.bbox("all"))

        canvas.bind("<Configure>", _resize_inner)

        def _wheel(e):
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        
        container.bind("<Enter>", lambda _: canvas.bind_all("<MouseWheel>", _wheel))
        container.bind("<Leave>", lambda _: canvas.unbind_all("<MouseWheel>"))

        self._fill_left(inner)

    def _fill_left(self, parent):
        pad = dict(padx=16, pady=3)

        # ── K Factor ─────────────────────────────────────────────────────────
        self._section(parent, "PARAMETRIC CHART K FACTOR")
        row = tk.Frame(parent, bg=self.theme["PANEL_BG"])
        row.pack(fill="x", **pad)
        tk.Label(row, text="Utilisation Factor", bg=self.theme["PANEL_BG"],
                 fg=self.theme["MUTED"], font=("Segoe UI", 8)).pack(side="left")
        self.k_lbl = tk.Label(row, text="0.42", bg=self.theme["PANEL_BG"],
                               fg=self.theme["ACCENT"], font=("Consolas", 10, "bold"))
        self.k_lbl.pack(side="right")

        self.k_var = tk.DoubleVar(value=0.42)
        ttk.Scale(parent, from_=0.10, to=1.0, orient="horizontal",
                  variable=self.k_var,
                  command=lambda v: (
                      self.k_lbl.config(text=f"{float(v):.2f}"),
                      self._schedule_calculate()
                  )).pack(fill="x", padx=16, pady=(0, 6))

        # ── Parameter Groups ──────────────────────────────────────────────────
        self.entries = {}

        self._add_fields_group(parent, "ELECTRICAL SPECIFICATIONS", [
            ("Power Rating",   "kVA",   "kva",          "100"),
            ("Number of Phases", "qty", "num_phases",    "3"),
            ("HV Voltage",     "V",     "hv_voltage",   "11000"),
            ("LV Voltage",     "V",     "lv_voltage",   "433"),
            ("Frequency",      "Hz",    "frequency",    "50"),
            ("Flux Density",   "T",     "flux_density", "1.6"),
            ("LV Turns (N₂)",  "turns", "lv_turns",     "76"),
            ("Stacking Factor", "",     "stack_factor", "0.97"),
        ])

        self._add_fields_group(parent, "CORE LIMB & STEPS", [
            ("Rounding-off Factor", "", "round_factor", "0.935"),
            ("Number of Steps", "",     "num_steps",    "9"),
            ("Step Widths (desc)", "mm", "step_widths",  "110, 105, 100, 90, 80, 70, 60, 50, 40"),
        ])

        self._add_fields_group(parent, "LV WINDING DETAILS", [
            ("Bare Strip Width",  "mm", "lv_bare_w",    "11.0"),
            ("Bare Strip Thick.", "mm", "lv_bare_t",    "4.5"),
            ("Covering Thickness","mm", "lv_covering",  "0.4"),
            ("Strip Gap",         "mm", "lv_strip_gap", "0.1"),
            ("Placement (Width)", "qty","lv_place_w",   "1"),
            ("Placement (Depth)", "qty","lv_place_d",   "2"),
            ("Turns per Layer",   "qty","lv_turns_layer","38"),
            ("Number of Layers",  "qty","lv_layers",    "2"),
            ("Inter-layer Insul.","mm", "lv_inter_ins", "0.25"),
            ("Extra Turns Space", "turns","lv_extra_space","2"),
            ("End Packing (side)","mm", "lv_end_packing","5.0"),
        ])

        self._add_fields_group(parent, "HV WINDING DETAILS", [
            ("Bare Wire Diam.",   "mm", "hv_bare_d",    "1.7"),
            ("Covering Thickness","mm", "hv_covering",  "0.2"),
            ("Inter-turn Gap",    "mm", "hv_turn_gap",  "0.05"),
            ("Inter-layer Insul.","mm", "hv_inter_ins", "0.1"),
            ("Coils per Phase",   "qty","hv_coils",     "4"),
            ("Number of Layers",  "qty","hv_layers",    "17"),
            ("Turns per Layer",   "qty","hv_turns_layer","53"),
            ("Tapping Percentage","%",  "hv_tapping",   "5.0"),
        ])

        self._add_fields_group(parent, "COIL CLEARANCES & STRUCTURE", [
            ("Core to LV Gap",    "mm", "gap_core_lv",  "3.0"),
            ("LV to HV Gap",      "mm", "gap_lv_hv",    "10.0"),
            ("Yoke to HV Clearance","mm","gap_yoke_hv", "25.0"),
            ("HV Inter-Coil Gap", "mm", "gap_hv_coils", "7.0"),
            ("HV Tap Coil Gap",   "mm", "gap_hv_tap",   "10.0"),
            ("Phase-Phase Gap",   "mm", "gap_phases",   "13.0"),
        ])

        self._add_fields_group(parent, "LOSS, COOLING & TANK INPUTS", [
            ("Aluminium Resistivity @ 75°C", "ohm-cm", "resistivity", "0.0345"),
            ("Core Loss Curve Point 1", "T", "core_loss_b1", "1.6"),
            ("Core Loss Value 1", "W/kg", "core_loss_16", "1.0"),
            ("Core Loss Curve Point 2", "T", "core_loss_b2", "1.8"),
            ("Core Loss Value 2", "W/kg", "core_loss_18", "1.9"),
            ("Magnetising Curve Point 1", "T", "mag_va_b1", "1.6"),
            ("Magnetising VA/kg Value 1", "VA/kg", "mag_va_16", "1.6"),
            ("Magnetising Curve Point 2", "T", "mag_va_b2", "1.8"),
            ("Magnetising VA/kg Value 2", "VA/kg", "mag_va_18", "7.0"),
            ("Core Loss Handling Allowance", "%", "core_loss_extra_pct", "25"),
            ("Magnetising Current Handling Allowance", "%", "handling_extra_pct", "200"),
            ("Stray Loss per kVA", "W/kVA", "stray_w_per_kva", "1.0"),
            ("Tank End Clearance", "mm", "tank_end_clearance", "25"),
            ("Tank Side Clearance", "mm", "tank_side_clearance", "40"),
            ("Tank Bottom Clearance", "mm", "tank_bottom_clearance", "40"),
            ("Bottom Yoke Insulation", "mm", "bottom_yoke_insulation", "5"),
            ("Tap Switch Base Gap", "mm", "switch_base_gap", "20"),
            ("Tap Switch Height", "mm", "switch_height", "90"),
            ("Tank Cover Clearance", "mm", "tank_cover_clearance", "40"),
            ("Tank Heat Dissipation", "W/m²", "tank_dissipation", "500"),
        ])

        # ── Configuration ─────────────────────────────────────────────────────
        self._section(parent, "CONFIGURATION")

        tk.Label(parent, text="HV Winding Connection", bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(2, 1))
        self.hv_conn_var = tk.StringVar(value="Delta")
        hvf = tk.Frame(parent, bg=self.theme["PANEL_BG"])
        hvf.pack(fill="x", padx=16, pady=(0, 6))
        for opt, sym in [("Delta", "  Δ"), ("Star", "  Y")]:
            tk.Radiobutton(hvf, text=opt + sym, value=opt,
                           variable=self.hv_conn_var,
                           bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], selectcolor=self.theme["PANEL_BG"],
                           activebackground=self.theme["PANEL_BG"],
                           font=("Segoe UI", 9),
                           indicatoron=False,
                           relief="groove", bd=1,
                           padx=10, pady=4,
                           cursor="hand2",
                           command=self._schedule_calculate).pack(side="left", expand=True,
                                                fill="x", padx=(0, 4))

        tk.Label(parent, text="LV Winding Connection", bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(2, 1))
        self.lv_conn_var = tk.StringVar(value="Star")
        lvf = tk.Frame(parent, bg=self.theme["PANEL_BG"])
        lvf.pack(fill="x", padx=16, pady=(0, 6))
        for opt, sym in [("Star", "  Y"), ("Delta", "  Δ")]:
            tk.Radiobutton(lvf, text=opt + sym, value=opt,
                           variable=self.lv_conn_var,
                           bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], selectcolor=self.theme["PANEL_BG"],
                           activebackground=self.theme["PANEL_BG"],
                           font=("Segoe UI", 9),
                           indicatoron=False,
                           relief="groove", bd=1,
                           padx=10, pady=4,
                           cursor="hand2",
                           command=self._schedule_calculate).pack(side="left", expand=True,
                                                fill="x", padx=(0, 4))



        tk.Label(parent, text="Core Shape Type", bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(2, 1))
        self.core_var = tk.StringVar(value="Circular")
        cf = tk.Frame(parent, bg=self.theme["PANEL_BG"])
        cf.pack(fill="x", padx=16, pady=(0, 6))
        for opt in ["Circular", "Rectangular"]:
            tk.Radiobutton(cf, text=opt, value=opt,
                           variable=self.core_var,
                           bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], selectcolor=self.theme["PANEL_BG"],
                           activebackground=self.theme["PANEL_BG"],
                           font=("Segoe UI", 9),
                           indicatoron=False,
                           relief="groove", bd=1,
                           padx=10, pady=4,
                           cursor="hand2",
                           command=self._schedule_calculate).pack(side="left", expand=True,
                                                fill="x", padx=(0, 4))

        # ── Graph Selection ───────────────────────────────────────────────────
        self._section(parent, "PARAMETRIC GRAPH SELECT")
        self.graph_var = tk.StringVar(value=self.GRAPH_OPTIONS[0])
        for opt in self.GRAPH_OPTIONS:
            tk.Radiobutton(parent, text=opt, value=opt,
                           variable=self.graph_var,
                           bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], selectcolor=self.theme["PANEL_BG"],
                           activebackground=self.theme["PANEL_BG"],
                           font=("Segoe UI", 9),
                           anchor="w",
                           cursor="hand2",
                           command=self._schedule_calculate).pack(fill="x", padx=16, pady=1)

        tk.Frame(parent, bg=self.theme["PANEL_BG"], height=8).pack()

        # ── Calculate Button ──────────────────────────────────────────────────
        btn = tk.Button(parent, text="▶  Calculate & Update",
                        bg=self.theme["ACCENT"], fg="white",
                        font=("Segoe UI", 10, "bold"),
                        relief="flat", bd=0,
                        padx=14, pady=10,
                        cursor="hand2",
                        activebackground=self.theme["ACCENT_DARK"],
                        activeforeground="white",
                        command=self._on_calculate)
        btn.pack(fill="x", padx=16, pady=(6, 20))

    def _section(self, parent, text):
        """Horizontal rule + section label."""
        f = tk.Frame(parent, bg=self.theme["PANEL_BG"])
        f.pack(fill="x", padx=16, pady=(10, 2))
        tk.Label(f, text=text, bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
                 font=("Segoe UI", 7, "bold")).pack(side="left")
        tk.Frame(f, bg=self.theme["BORDER"], height=1).pack(side="left", fill="x",
                                               expand=True, padx=(6, 0),
                                               pady=5)

    def _add_fields_group(self, parent, title, fields):
        self._section(parent, title)
        for label, unit, key, default in fields:
            lrow = tk.Frame(parent, bg=self.theme["PANEL_BG"])
            lrow.pack(fill="x", padx=16, pady=1)
            tk.Label(lrow, text=label, bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"],
                     font=("Segoe UI", 9)).pack(side="left")
            if unit:
                tk.Label(lrow, text=unit, bg=self.theme["PANEL_BG"], fg=self.theme["MUTED"],
                         font=("Segoe UI", 8)).pack(side="right")
            e = ttk.Entry(parent, width=28)
            e.insert(0, default)
            e.pack(fill="x", padx=16, pady=(1, 5))
            e.bind("<Return>", self._schedule_calculate)
            e.bind("<FocusOut>", self._schedule_calculate)
            e.bind("<KeyRelease>", self._schedule_calculate)
            self.entries[key] = e

    # ── Right panel ───────────────────────────────────────────────────────────
    def _build_right_panel(self, parent):
        container = tk.Frame(parent, bg=self.theme["BG"])
        self.main_container = container
        container.pack(side="right", fill="both", expand=True)

        canvas = tk.Canvas(container, bg=self.theme["BG"], highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=self.theme["BG"])
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        self._right_canvas = canvas
        self._right_scrollbar = sb
        self._right_inner = inner
        self._right_window_id = win_id

        def _on_configure(e):
            if getattr(self, "_3d_fullscreen", False):
                height = canvas.winfo_height()
            else:
                height = max(canvas.winfo_height(), inner.winfo_reqheight())
            canvas.itemconfig(win_id, width=canvas.winfo_width(), height=height)
            canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), height))

        inner.bind("<Configure>", _on_configure)
        canvas.bind("<Configure>", _on_configure)

        def _wheel(e):
            if getattr(self, "_3d_fullscreen", False):
                return "break"
            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        container.bind("<Enter>", lambda _: canvas.bind_all("<MouseWheel>", _wheel))
        container.bind("<Leave>", lambda _: canvas.unbind_all("<MouseWheel>"))

        # ── Notebook / Tabs frame ─────────────────────────────────────────────
        notebook_frame = tk.Frame(inner, bg=self.theme["BG"])
        notebook_frame.pack(fill="both", expand=True, padx=20, pady=(16, 8))

        self.notebook = ttk.Notebook(notebook_frame)
        self.notebook.pack(fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_results_tab_changed)

        # Tab 1: Cross-Section Visualizer
        self.tab_vis = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_vis, text="Cross-Section Visualizer")

        self.fig_vis = Figure(figsize=(8, 4.5), dpi=100)
        self.fig_vis.patch.set_facecolor(self.theme["BG"])
        self.ax_vis = self.fig_vis.add_subplot(111)

        self.canvas_vis = FigureCanvasTkAgg(self.fig_vis, master=self.tab_vis)
        self.canvas_vis.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        # Tab 2: Core Stack Table
        self.tab_core = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_core, text="Core Stack Table")

        scroll_core = ttk.Scrollbar(self.tab_core)
        scroll_core.pack(side="right", fill="y")

        self.tree_core = ttk.Treeview(self.tab_core, columns=("step", "width", "cum_stack", "stack", "area"),
                                      show="headings", yscrollcommand=scroll_core.set)
        scroll_core.config(command=self.tree_core.yview)

        self.tree_core.heading("step", text="Step No.")
        self.tree_core.heading("width", text="Step Width (mm)")
        self.tree_core.heading("cum_stack", text="Cumulative Stack (mm)")
        self.tree_core.heading("stack", text="Step Stack Height (mm)")
        self.tree_core.heading("area", text="Gross Area (sq mm)")

        for col in ("step", "width", "cum_stack", "stack", "area"):
            self.tree_core.column(col, anchor="center", width=110)
        self.tree_core.pack(fill="both", expand=True, padx=10, pady=10)

        # Tab 3: Coil Diameters Table
        self.tab_coils = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_coils, text="Coil Diameters Table")

        scroll_coils = ttk.Scrollbar(self.tab_coils)
        scroll_coils.pack(side="right", fill="y")

        self.tree_coils = ttk.Treeview(self.tab_coils, columns=("desc", "r_op", "r_val", "d_op", "d_val"),
                                       show="headings", yscrollcommand=scroll_coils.set)
        scroll_coils.config(command=self.tree_coils.yview)

        self.tree_coils.heading("desc", text="Description")
        self.tree_coils.heading("r_op", text="Radius Operation")
        self.tree_coils.heading("r_val", text="Radius (mm)")
        self.tree_coils.heading("d_op", text="Diameter Operation")
        self.tree_coils.heading("d_val", text="Diameter (mm)")

        self.tree_coils.column("desc", anchor="w", width=220)
        self.tree_coils.column("r_op", anchor="center", width=100)
        self.tree_coils.column("r_val", anchor="center", width=100)
        self.tree_coils.column("d_op", anchor="center", width=100)
        self.tree_coils.column("d_val", anchor="center", width=100)
        self.tree_coils.pack(fill="both", expand=True, padx=10, pady=10)

        # Tab 4: Parametric Analysis Charts
        self.tab_charts = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_charts, text="Parametric Analysis Charts")

        self.fig_charts = Figure(figsize=(8, 4.5), dpi=100)
        self.fig_charts.patch.set_facecolor(self.theme["BG"])
        self.ax_charts = self.fig_charts.add_subplot(111)

        self.canvas_charts = FigureCanvasTkAgg(self.fig_charts, master=self.tab_charts)
        self.canvas_charts.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
        self.canvas_charts.mpl_connect("motion_notify_event", self._on_hover)
        self.canvas_charts.mpl_connect("axes_leave_event",    self._on_leave)

        # Tab 5: Realistic 3D Transformer
        self.tab_3d = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_3d, text="3D Transformer")

        model_controls = tk.Frame(self.tab_3d, bg=self.theme["BG"])
        model_controls.pack(fill="x", padx=12, pady=(10, 4))

        tk.Label(model_controls, text="Part view:", bg=self.theme["BG"],
                 fg=self.theme["MUTED"], font=("Segoe UI", 9)).pack(side="left")
        self.model_part_var = tk.StringVar(value=self._model_focus)
        self.model_part_cb = ttk.Combobox(
            model_controls, textvariable=self.model_part_var,
            values=self.MODEL_PART_OPTIONS, state="readonly", width=16,
        )
        self.model_part_cb.pack(side="left", padx=(6, 8))
        self.model_part_cb.bind("<<ComboboxSelected>>", self._on_model_part_selected)

        tk.Button(model_controls, text="Show All", command=lambda: self._set_model_focus("Full Model"),
                  bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], relief="flat",
                  padx=9, pady=4, cursor="hand2").pack(side="left", padx=(0, 5))

        tk.Button(model_controls, text="Zoom +", command=lambda: self._zoom_model(1.22),
                  bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], relief="flat",
                  padx=10, pady=4, cursor="hand2").pack(side="left", padx=(0, 5))
        tk.Button(model_controls, text="Zoom -", command=lambda: self._zoom_model(1 / 1.22),
                  bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], relief="flat",
                  padx=10, pady=4, cursor="hand2").pack(side="left", padx=(0, 5))
        tk.Button(model_controls, text="Reset View", command=self._reset_model_view,
                  bg=self.theme["PANEL_BG"], fg=self.theme["TEXT"], relief="flat",
                  padx=10, pady=4, cursor="hand2").pack(side="left")

        self.label_3d_title = tk.Label(
            self.tab_3d, text="Full Transformer Model", bg=self.theme["BG"],
            fg=self.theme["TEXT"], font=("Segoe UI", 12, "bold"), anchor="w",
        )
        self.label_3d_title.pack(fill="x", padx=12, pady=(4, 0))
        self.label_3d_specs = tk.Label(
            self.tab_3d, text="", bg=self.theme["BG"], fg=self.theme["MUTED"],
            font=("Segoe UI", 9), anchor="w",
        )
        self.label_3d_specs.pack(fill="x", padx=12)

        self.label_3d_info = tk.Label(
            self.tab_3d,
            text="Drag to rotate. Scroll over the model to zoom.",
            bg=self.theme["BG"],
            fg=self.theme["MUTED"],
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        )
        self.label_3d_info.pack(fill="x", padx=12, pady=(10, 0))

        self.fig_3d = Figure(figsize=(8, 4.8), dpi=100)
        self.fig_3d.patch.set_facecolor(self.theme["BG"])
        self.ax_3d = self.fig_3d.add_subplot(111, projection="3d")

        self.canvas_3d = FigureCanvasTkAgg(self.fig_3d, master=self.tab_3d)
        self.canvas_3d.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)
        self.canvas_3d.mpl_connect("scroll_event", self._on_model_scroll)

        # Input-driven design drawings and performance calculations.
        self.tab_design = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_design, text="Transformer Design")
        self.design_view = TransformerDesignView(self.tab_design, self.theme)
        self.design_view.pack(fill="both", expand=True)

        # ── Results frame ────────────────────────────────────────────────────
        self.results_outer = tk.Frame(inner, bg=self.theme["BG"])
        self.results_outer.pack(fill="x", padx=20, pady=(0, 16))

        self._section_right(self.results_outer, "DESIGN OUTPUT SUMMARY")
        self.results_grid = tk.Frame(self.results_outer, bg=self.theme["BG"])
        self.results_grid.pack(fill="x")

    def _on_results_tab_changed(self, _event=None):
        """Give the 3D view the full right-panel height while it is active."""
        if not hasattr(self, "notebook") or not hasattr(self, "results_outer"):
            return
        if self.notebook.select() in (str(self.tab_3d), str(self.tab_design)):
            self._3d_fullscreen = True
            self.results_outer.pack_forget()
            self._right_scrollbar.pack_forget()
            if self.notebook.select() == str(self.tab_3d):
                self._model_zoom = 1.0
                self.model_part_var.set(self._model_focus)
                self.after_idle(self._fit_3d_panel)
                if self._last_3d_design is not None:
                    self._draw_transformer_3d(self._last_3d_design)
            else:
                self.after_idle(self._fit_3d_panel)
        else:
            self._3d_fullscreen = False
            if not self._right_scrollbar.winfo_manager():
                self._right_scrollbar.pack(side="right", fill="y")
            if not self.results_outer.winfo_manager():
                self.results_outer.pack(fill="x", padx=20, pady=(0, 16))
            self._on_right_content_resize()

    def _fit_3d_panel(self):
        if not getattr(self, "_3d_fullscreen", False):
            return
        width = self._right_canvas.winfo_width()
        height = self._right_canvas.winfo_height()
        self._right_canvas.itemconfig(self._right_window_id, width=width, height=height)
        self._right_canvas.configure(scrollregion=(0, 0, width, height))
        self._right_canvas.yview_moveto(0)
        if self.notebook.select() == str(self.tab_3d) and self._last_3d_design is not None:
            self._draw_transformer_3d(self._last_3d_design)

    def _on_right_content_resize(self, _event=None):
        if not hasattr(self, "_right_canvas"):
            return
        height = max(self._right_canvas.winfo_height(), self._right_inner.winfo_reqheight())
        self._right_canvas.itemconfig(self._right_window_id, width=self._right_canvas.winfo_width(), height=height)
        self._right_canvas.configure(scrollregion=(0, 0, self._right_canvas.winfo_width(), height))

    def _section_right(self, parent, text):
        f = tk.Frame(parent, bg=self.theme["BG"])
        f.pack(fill="x", pady=(0, 6))
        tk.Label(f, text=text, bg=self.theme["BG"], fg=self.theme["MUTED"],
                 font=("Segoe UI", 7, "bold")).pack(side="left")
        tk.Frame(f, bg=self.theme["BORDER"], height=1).pack(side="left", fill="x",
                                               expand=True, padx=(8, 0),
                                               pady=5)

    def _style_ax(self, ax):
        ax.set_facecolor(self.theme["PANEL_BG"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(self.theme["BORDER"])
        ax.spines["bottom"].set_color(self.theme["BORDER"])
        ax.tick_params(colors=self.theme["MUTED"], labelsize=8)
        ax.xaxis.label.set_color(self.theme["MUTED"])
        ax.yaxis.label.set_color(self.theme["MUTED"])
        ax.title.set_color(self.theme["TEXT"])
        ax.grid(True, color=self.theme["BORDER"], linestyle="--", linewidth=0.6, alpha=0.7)

    def _clamp(self, value, min_value, max_value):
        return max(min_value, min(max_value, value))

    def _tag_model_artist(self, artist, part):
        if artist is None or not part:
            return artist
        try:
            artist.set_gid(part)
            artist.set_picker(True)
            if hasattr(artist, "set_pickradius"):
                artist.set_pickradius(8)
        except Exception:
            pass
        self._model_artists.append(artist)
        return artist

    def _show_model_part(self, part):
        focus = getattr(self, "_model_focus", "Full Model")
        if focus == "Full Model":
            return True
        if focus == "LV + HV Coils":
            return part in ("LV Winding", "HV Winding")
        return focus == part

    def _model_bounds_with_zoom(self, ax, bounds):
        xmin, xmax, ymin, ymax, zmin, zmax = bounds
        zoom = self._clamp(getattr(self, "_model_zoom", 1.0), 0.45, 4.5)
        cx, cy, cz = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0, (zmin + zmax) / 2.0
        hx = max((xmax - xmin) / (2.0 * zoom), 0.20)
        hy = max((ymax - ymin) / (2.0 * zoom), 0.20)
        hz = max((zmax - zmin) / (2.0 * zoom), 0.20)
        ax.set_xlim(cx - hx, cx + hx)
        ax.set_ylim(cy - hy, cy + hy)
        ax.set_zlim(cz - hz, cz + hz)
        ax.set_box_aspect((2 * hx, 2 * hy, 2 * hz))

    def _box3d(self, ax, center, size, facecolor, edgecolor=None, alpha=1.0, linewidth=0.7, part=None):
        cx, cy, cz = center
        sx, sy, sz = size
        x0, x1 = cx - sx / 2.0, cx + sx / 2.0
        y0, y1 = cy - sy / 2.0, cy + sy / 2.0
        z0, z1 = cz - sz / 2.0, cz + sz / 2.0
        points = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        faces = [[points[i] for i in face] for face in (
            (0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
            (2, 3, 7, 6), (1, 2, 6, 5), (0, 3, 7, 4),
        )]
        base_rgb = to_rgb(facecolor)
        face_shades = (0.68, 1.18, 0.88, 0.78, 0.72, 0.94)
        shaded_faces = [(*[min(1.0, channel * shade) for channel in base_rgb], alpha)
                        for shade in face_shades]
        self._queue_model_faces(faces, shaded_faces,
                                edgecolor or self.theme["BORDER"], linewidth)

    def _queue_model_faces(self, faces, colors, edgecolor=None, linewidth=0.0):
        """Collect polygons for one depth-sorted scene mesh."""
        if not hasattr(self, "_model_faces"):
            self._model_faces = []
            self._model_facecolors = []
            self._model_edgecolors = []
            self._model_linewidths = []
        if len(colors) == 4 and isinstance(colors[0], (int, float)):
            colors = [colors] * len(faces)
        self._model_faces.extend(faces)
        self._model_facecolors.extend(colors)
        self._model_edgecolors.extend([edgecolor or "none"] * len(faces))
        self._model_linewidths.extend([linewidth] * len(faces))

    def _cylinder3d(self, ax, center, radius_x, radius_y, height, color, alpha=1.0, segments=24, part=None):
        cx, cy, cz = center
        theta = np.linspace(0, 2 * np.pi, segments)
        z0, z1 = cz - height / 2.0, cz + height / 2.0
        faces = []
        for index in range(segments - 1):
            a, b = theta[index], theta[index + 1]
            faces.append([(cx + radius_x * math.cos(a), cy + radius_y * math.sin(a), z0),
                          (cx + radius_x * math.cos(b), cy + radius_y * math.sin(b), z0),
                          (cx + radius_x * math.cos(b), cy + radius_y * math.sin(b), z1),
                          (cx + radius_x * math.cos(a), cy + radius_y * math.sin(a), z1)])
        faces.append([(cx + radius_x * math.cos(t), cy + radius_y * math.sin(t), z1) for t in theta])
        faces.append([(cx + radius_x * math.cos(t), cy + radius_y * math.sin(t), z0) for t in theta[::-1]])
        self._queue_model_faces(faces, to_rgba(color, alpha), edgecolor="none")

    def _cylinder3d_x(self, ax, center, length, radius_y, radius_z, color,
                      alpha=1.0, segments=24, part=None):
        """A capped looking horizontal cylinder whose long axis follows X."""
        cx, cy, cz = center
        theta = np.linspace(0, 2 * np.pi, segments)
        x0, x1 = cx - length / 2.0, cx + length / 2.0
        ring0 = [(x0, cy + radius_y * math.cos(t), cz + radius_z * math.sin(t)) for t in theta]
        ring1 = [(x1, cy + radius_y * math.cos(t), cz + radius_z * math.sin(t)) for t in theta]
        faces = [[ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]] for i in range(segments - 1)]
        faces.extend([ring0[::-1], ring1])
        self._queue_model_faces(faces, to_rgba(color, alpha), edgecolor="none")

    def _cylinder3d_y(self, ax, center, length, radius_x, radius_z, color,
                      alpha=1.0, segments=18, part=None):
        """A horizontal cylinder whose long axis follows Y, useful for wheels."""
        cx, cy, cz = center
        theta = np.linspace(0, 2 * np.pi, segments)
        y0, y1 = cy - length / 2.0, cy + length / 2.0
        ring0 = [(cx + radius_x * math.cos(t), y0, cz + radius_z * math.sin(t)) for t in theta]
        ring1 = [(cx + radius_x * math.cos(t), y1, cz + radius_z * math.sin(t)) for t in theta]
        faces = [[ring0[i], ring0[i + 1], ring1[i + 1], ring1[i]] for i in range(segments - 1)]
        faces.extend([ring0, ring1[::-1]])
        self._queue_model_faces(faces, to_rgba(color, alpha), edgecolor="none")

    def _winding3d(self, ax, center, radius_x, radius_y, height, visual_turns, color, highlight, part):
        cx, cy, cz = center
        self._cylinder3d(ax, center, radius_x, radius_y, height, color,
                         alpha=0.10, segments=24, part=part)
        turns = max(10, min(int(visual_turns), 16))
        points = max(180, turns * 14)
        theta = np.linspace(0, 2 * np.pi * turns, points)
        z = np.linspace(cz - height / 2.0, cz + height / 2.0, points)
        x = cx + radius_x * np.cos(theta)
        y = cy + radius_y * np.sin(theta)
        line, = ax.plot(x, y, z, color=color, linewidth=1.0, alpha=0.98, solid_capstyle="round")

    def _ring3d(self, ax, center, outer_x, outer_y, inner_x, inner_y, thickness, color, part=None):
        """Create one closed elliptical conductor turn as depth-sorted polygons."""
        cx, cy, cz = center
        segments = 10
        angles = np.linspace(0, 2 * np.pi, segments + 1)
        z0, z1 = cz - thickness / 2.0, cz + thickness / 2.0
        faces = []
        for index in range(segments):
            a, b = angles[index], angles[index + 1]
            outer_a = (cx + outer_x * math.cos(a), cy + outer_y * math.sin(a))
            outer_b = (cx + outer_x * math.cos(b), cy + outer_y * math.sin(b))
            inner_a = (cx + inner_x * math.cos(a), cy + inner_y * math.sin(a))
            inner_b = (cx + inner_x * math.cos(b), cy + inner_y * math.sin(b))
            faces.append([(outer_a[0], outer_a[1], z1), (outer_b[0], outer_b[1], z1),
                          (inner_b[0], inner_b[1], z1), (inner_a[0], inner_a[1], z1)])
            faces.append([(outer_a[0], outer_a[1], z0), (inner_a[0], inner_a[1], z0),
                          (inner_b[0], inner_b[1], z0), (outer_b[0], outer_b[1], z0)])
            faces.append([(outer_a[0], outer_a[1], z0), (outer_b[0], outer_b[1], z0),
                          (outer_b[0], outer_b[1], z1), (outer_a[0], outer_a[1], z1)])
            faces.append([(inner_a[0], inner_a[1], z0), (inner_a[0], inner_a[1], z1),
                          (inner_b[0], inner_b[1], z1), (inner_b[0], inner_b[1], z0)])
        self._queue_model_faces(faces, to_rgba(color, 1.0), edgecolor="#5b4031", linewidth=0.10)

    def _draw_flux3d(self, ax, phase_positions, y_front, top_z, bottom_z, strength):
        alpha = 0.20 + 0.34 * strength
        color = "#38bdf8" if self.theme["name"] == "dark" else "#0284c7"
        for index in range(5):
            inset = index * 0.09
            x0 = phase_positions[0] - 0.34 + inset
            x1 = phase_positions[-1] + 0.34 - inset
            z0 = bottom_z + 0.22 + inset
            z1 = top_z - 0.22 - inset
            y = y_front - index * 0.025
            line, = ax.plot([x0, x1, x1, x0, x0], [y, y, y, y, y], [z0, z0, z1, z1, z0],
                            color=color, linewidth=1.15, alpha=alpha)
            self._tag_model_artist(line, "Flux Path")

    def _on_model_part_selected(self, *_):
        if "model_part_var" in self.__dict__:
            self._set_model_focus(self.model_part_var.get())

    def _set_model_focus(self, part):
        if part not in self.MODEL_PART_OPTIONS:
            part = "Full Model"
        self._model_focus = part
        self._model_zoom = 1.0
        if "model_part_var" in self.__dict__:
            self.model_part_var.set(part)
        if self._last_3d_design is not None:
            self._draw_transformer_3d(self._last_3d_design)

    def _reset_model_view(self):
        self._model_zoom = 1.0
        self._set_model_focus("Full Model")

    def _zoom_model(self, factor):
        old_zoom = getattr(self, "_model_zoom", 1.0)
        new_zoom = self._clamp(old_zoom * factor, 0.55, 4.5)
        actual_factor = new_zoom / old_zoom
        self._model_zoom = new_zoom
        if actual_factor == 1.0 or not hasattr(self, "ax_3d"):
            return
        ax = self.ax_3d
        for get_limits, set_limits in (
            (ax.get_xlim3d, ax.set_xlim3d),
            (ax.get_ylim3d, ax.set_ylim3d),
            (ax.get_zlim3d, ax.set_zlim3d),
        ):
            low, high = get_limits()
            center = (low + high) / 2.0
            half_range = (high - low) / (2.0 * actual_factor)
            set_limits(center - half_range, center + half_range)
        self.canvas_3d.draw_idle()

    def _on_model_scroll(self, event):
        if event.inaxes is not getattr(self, "ax_3d", None):
            return
        self._zoom_model(1.15 if event.button == "up" else 1 / 1.15)

    def _draw_transformer_3d(self, design):
        if not hasattr(self, "ax_3d"):
            return

        self._last_3d_design = dict(design)
        self._model_artists = []
        self._model_faces = []
        self._model_facecolors = []
        self._model_edgecolors = []
        self._model_linewidths = []
        focus = getattr(self, "_model_focus", "Full Model")
        ax = self.ax_3d
        ax.clear()
        self.fig_3d.patch.set_facecolor(self.theme["BG"])
        ax.set_facecolor(self.theme["BG"])
        ax.set_axis_off()
        ax.view_init(elev=24, azim=-44)
        ax.set_proj_type("ortho")

        kva = max(design["kva"], 1.0)
        hv_voltage = max(abs(design["hv_voltage"]), 1.0)
        lv_voltage = max(abs(design["lv_voltage"]), 1.0)
        frequency = max(abs(design["frequency"]), 1.0)
        flux_density = max(abs(design["flux_density"]), 0.1)
        core_diameter = max(design["core_diameter"], 1.0)
        window_height = max(design["window_height"], core_diameter)
        limb_centre = max(design["limb_centre"], core_diameter * 1.25)
        lv_turns = max(design["lv_turns"], 1.0)
        hv_turns = max(design["hv_turns"], lv_turns)

        core_width = self._clamp(core_diameter / 175.0, 0.42, 0.82)
        core_depth = core_width * 0.74
        window = self._clamp(window_height / max(core_diameter, 1.0) * 0.98, 1.45, 3.2)
        spacing = self._clamp(limb_centre / max(core_diameter, 1.0) * 0.78, 0.95, 1.75)
        phase_count = 1 if int(design["num_phases"]) == 1 else 3
        phase_positions = [0.0] if phase_count == 1 else [-(spacing), 0.0, spacing]
        total_width = (phase_positions[-1] - phase_positions[0]) + core_width * 2.25
        top_z = window / 2.0 + core_width / 2.0
        bottom_z = -top_z

        border = self.theme["BORDER"]
        steel = "#64748b"
        steel_edge = "#cbd5e1" if self.theme["name"] == "dark" else "#334155"
        tank = "#1e3a8a" if self.theme["name"] == "dark" else "#93c5fd"
        tank_edge = "#334155"
        lv_color = "#f59e0b"
        hv_color = "#dc2626"

        tank_width = total_width + 0.92
        tank_depth = core_depth + 1.36
        tank_height = window + core_width * 2.45

        if self._show_model_part("Tank"):
            self._box3d(ax, (0, 0.06, 0), (tank_width, tank_depth, tank_height), tank, tank_edge,
                        alpha=0.14 if focus == "Full Model" else 0.32, linewidth=0.5, part="Tank")
            self._box3d(ax, (0, 0.0, bottom_z - 0.18), (tank_width + 0.18, tank_depth + 0.12, 0.16),
                        "#334155", "#1e293b", alpha=0.95, linewidth=0.45, part="Tank")

        if self._show_model_part("Core"):
            for x in phase_positions:
                self._box3d(ax, (x, 0, 0), (core_width, core_depth, window + core_width), steel, steel_edge,
                            alpha=0.96, part="Core")
            self._box3d(ax, (0, 0, top_z), (total_width, core_depth, core_width), steel, steel_edge,
                        alpha=0.96, part="Core")
            self._box3d(ax, (0, 0, bottom_z), (total_width, core_depth, core_width), steel, steel_edge,
                        alpha=0.96, part="Core")

        lv_outer_ratio = self._clamp(design["lv_outer"] / core_diameter, 1.04, 1.55)
        hv_outer_ratio = self._clamp(design["hv_outer"] / core_diameter, lv_outer_ratio + 0.12, 2.2)
        lv_radius_x = core_width * 0.58 * lv_outer_ratio
        hv_radius_x = core_width * 0.58 * hv_outer_ratio
        lv_radius_y = lv_radius_x * 0.62
        hv_radius_y = hv_radius_x * 0.62
        coil_height = window * 0.82
        lv_visual_turns = int(self._clamp(7 + math.log10(lv_turns + 1) * 3.2, 9, 15))
        hv_visual_turns = int(self._clamp(8 + math.log10(hv_turns + 1) * 3.4, 10, 18))

        for x in phase_positions:
            if self._show_model_part("LV Winding"):
                self._winding3d(ax, (x, -0.01, 0), lv_radius_x, lv_radius_y, coil_height,
                                lv_visual_turns, lv_color, "#fde68a", "LV Winding")
            if self._show_model_part("HV Winding"):
                self._winding3d(ax, (x, -0.02, 0), hv_radius_x, hv_radius_y, coil_height * 0.96,
                                hv_visual_turns, hv_color, "#fecaca", "HV Winding")

        voltage_level = self._clamp(math.log10(hv_voltage + 1) / 5.0, 0.22, 1.0)
        bushing_height = 0.30 + voltage_level * 0.48
        bushing_z = tank_height / 2.0
        bushing_positions = phase_positions if phase_count == 3 else [-0.42, 0.42]
        if self._show_model_part("Bushings"):
            for row_y, terminal_color in ((-0.28, hv_color), (0.30, "#2563a6")):
                for x in bushing_positions:
                    base_z = bushing_z + 0.06
                    self._cylinder3d(ax, (x, row_y, base_z), 0.105, 0.085, 0.08,
                                     "#4b555d", alpha=1.0, part="Bushings")
                    body_height = bushing_height * (0.94 if row_y < 0 else 0.76)
                    self._cylinder3d(ax, (x, row_y, base_z + body_height / 2.0),
                                     0.047, 0.044, body_height, "#eee9d8", alpha=1.0, part="Bushings")
                    for rib in range(4):
                        rib_z = base_z + 0.10 + rib * (body_height - 0.16) / 3.0
                        rib_radius = 0.074 if rib % 2 == 0 else 0.067
                        self._cylinder3d(ax, (x, row_y, rib_z), rib_radius, rib_radius * 0.92,
                                         0.035, "#faf7eb", alpha=1.0, part="Bushings")
                    self._cylinder3d(ax, (x, row_y, base_z + body_height + 0.035),
                                     0.052, 0.048, 0.07, terminal_color, alpha=1.0, part="Bushings")

        ratio = hv_voltage / lv_voltage
        title = "Full Transformer Model" if focus == "Full Model" else f"{focus} Detail View"
        if hasattr(self, "label_3d_title"):
            self.label_3d_title.configure(text=title)
            self.label_3d_specs.configure(
                text=f"{kva:.1f} kVA  |  {hv_voltage:,.0f}/{lv_voltage:,.0f} V  |  "
                     f"ratio {ratio:.2f}:1  |  {frequency:.1f} Hz  |  "
                     f"Core Ø {core_diameter:.0f} mm  |  Window {window_height:.0f} mm")

        limit_x = tank_width / 2.0 + 0.45
        limit_y = tank_depth / 2.0 + 0.65
        limit_z = tank_height / 2.0 + bushing_height + 0.28
        xmin = phase_positions[0] - max(hv_radius_x, core_width) - 0.30
        xmax = phase_positions[-1] + max(hv_radius_x, core_width) + 0.30
        bounds_by_part = {
            "Full Model": (-limit_x, limit_x, -limit_y, limit_y, -limit_z, limit_z),
            "Tank": (-limit_x, limit_x, -limit_y, limit_y,
                     -tank_height / 2.0 - 0.18, tank_height / 2.0 + 0.18),
            "Core": (phase_positions[0] - core_width * 1.15, phase_positions[-1] + core_width * 1.15, -core_depth * 0.95, core_depth * 0.95, bottom_z - core_width * 0.85, top_z + core_width * 0.85),
            "LV Winding": (xmin, xmax, -lv_radius_y - 0.25, lv_radius_y + 0.25, -coil_height * 0.58, coil_height * 0.58),
            "HV Winding": (xmin, xmax, -hv_radius_y - 0.25, hv_radius_y + 0.25, -coil_height * 0.58, coil_height * 0.58),
            "LV + HV Coils": (xmin, xmax, -hv_radius_y - 0.25, hv_radius_y + 0.25, -coil_height * 0.58, coil_height * 0.58),
            "Bushings": (phase_positions[0] - 0.45, phase_positions[-1] + 0.45, -0.48, 0.48, tank_height / 2.0 - 0.10, tank_height / 2.0 + bushing_height + 0.24),
        }
        self._model_bounds_with_zoom(ax, bounds_by_part.get(focus, bounds_by_part["Full Model"]))

        # One collection lets Matplotlib sort every solid face against every other
        # face on each camera update. Separate cuboid collections can pop in front
        # of one another while the user rotates the model.
        scene = Poly3DCollection(
            self._model_faces,
            facecolors=self._model_facecolors,
            edgecolors=self._model_edgecolors,
            linewidths=self._model_linewidths,
            zsort="average",
        )
        ax.add_collection3d(scene)

        if "label_3d_info" in self.__dict__:
            self.label_3d_info.configure(
                bg=self.theme["BG"], fg=self.theme["MUTED"],
                text="Drag the model to rotate. Scroll over the model to zoom.")
        self.canvas_3d.draw_idle()

    def _get_float(self, key, fallback):
        try:
            return float(self.entries[key].get())
        except (ValueError, KeyError):
            return fallback


    def _schedule_calculate(self, *_):
        if not hasattr(self, "notebook"):
            return
        if self._calc_after_id is not None:
            try:
                self.after_cancel(self._calc_after_id)
            except Exception:
                pass
        self._calc_after_id = self.after(300, self._run_scheduled_calculate)

    def _run_scheduled_calculate(self):
        self._calc_after_id = None
        self._on_calculate()

    def _on_calculate(self):
        # 1. Get all inputs from fields with fallbacks
        kva = self._get_float("kva", 100.0)
        num_phases = int(self._get_float("num_phases", 3.0))
        hv_voltage = self._get_float("hv_voltage", 11000.0)
        lv_voltage = self._get_float("lv_voltage", 433.0)
        frequency = self._get_float("frequency", 50.0)
        flux_density = self._get_float("flux_density", 1.6)
        lv_turns = self._get_float("lv_turns", 76.0)
        stack_factor = self._get_float("stack_factor", 0.97)
        round_factor = self._get_float("round_factor", 0.935)



        # Winding Connection & Core type
        hv_conn = self.hv_conn_var.get()
        lv_conn = self.lv_conn_var.get()
        core_type = self.core_var.get()

        # LV Winding inputs
        lv_bare_w = self._get_float("lv_bare_w", 11.0)
        lv_bare_t = self._get_float("lv_bare_t", 4.5)
        lv_covering = self._get_float("lv_covering", 0.4)
        lv_strip_gap = self._get_float("lv_strip_gap", 0.1)
        lv_place_w = int(self._get_float("lv_place_w", 1.0))
        lv_place_d = int(self._get_float("lv_place_d", 2.0))
        lv_turns_layer = int(self._get_float("lv_turns_layer", 38.0))
        lv_layers = int(self._get_float("lv_layers", 2.0))
        lv_inter_ins = self._get_float("lv_inter_ins", 0.25)
        lv_extra_space = int(self._get_float("lv_extra_space", 2.0))
        lv_end_packing = self._get_float("lv_end_packing", 5.0)

        # HV Winding inputs
        hv_bare_d = self._get_float("hv_bare_d", 1.7)
        hv_covering = self._get_float("hv_covering", 0.2)
        hv_turn_gap = self._get_float("hv_turn_gap", 0.05)
        hv_inter_ins = self._get_float("hv_inter_ins", 0.1)
        hv_coils = int(self._get_float("hv_coils", 4.0))
        hv_layers = int(self._get_float("hv_layers", 17.0))
        hv_turns_layer = int(self._get_float("hv_turns_layer", 53.0))
        hv_tapping = self._get_float("hv_tapping", 5.0)

        # Clearances & Structure inputs
        gap_core_lv = self._get_float("gap_core_lv", 3.0)
        gap_lv_hv = self._get_float("gap_lv_hv", 10.0)
        gap_yoke_hv = self._get_float("gap_yoke_hv", 25.0)
        gap_hv_coils = self._get_float("gap_hv_coils", 7.0)
        gap_hv_tap = self._get_float("gap_hv_tap", 10.0)
        gap_phases = self._get_float("gap_phases", 13.0)

        # 2. Compute Electrical parameters
        if num_phases == 1:
            hv_factor = 1.0
            lv_factor = 1.0
        else:
            hv_factor = math.sqrt(3) if hv_conn == "Star" else 1.0
            lv_factor = math.sqrt(3) if lv_conn == "Star" else 1.0
        
        lv_ph = lv_voltage / lv_factor
        hv_ph = hv_voltage / hv_factor

        # Voltage per turn
        Et = lv_ph / lv_turns

        # Target gross core area in sq mm
        Ag_target = (Et * 1e6) / (4.44 * frequency * flux_density * stack_factor)

        # Target diameter in mm
        d_target = math.sqrt((Ag_target * 4) / (math.pi * round_factor))

        # Core diameter d
        d = round(d_target)

        # 3. Handle step widths auto-generation or parsing
        num_steps_str = self.entries["num_steps"].get().strip()
        try:
            n_steps = int(num_steps_str)
        except ValueError:
            n_steps = 9

        step_widths_str = self.entries["step_widths"].get().strip()
        ratios_map = {
            1: [0.71],
            2: [0.85, 0.53],
            3: [0.90, 0.70, 0.42],
            4: [0.92, 0.78, 0.60, 0.38],
            5: [0.93, 0.83, 0.70, 0.54, 0.34],
            6: [0.94, 0.86, 0.76, 0.62, 0.48, 0.32],
            7: [0.95, 0.88, 0.80, 0.70, 0.58, 0.44, 0.30],
            8: [0.96, 0.90, 0.84, 0.75, 0.64, 0.52, 0.38, 0.28],
            9: [0.965, 0.921, 0.877, 0.789, 0.702, 0.614, 0.526, 0.439, 0.351]
        }

        try:
            widths_list = [float(x.strip()) for x in step_widths_str.split(",") if x.strip()]
        except ValueError:
            widths_list = []

        if not step_widths_str or len(widths_list) != n_steps:
            if n_steps in ratios_map:
                ratios = ratios_map[n_steps]
            else:
                ratios = np.linspace(0.96, 0.30, n_steps).tolist()

            widths = [round(r * d) for r in ratios]
            step_widths_str = ", ".join(map(str, widths))
            self.entries["step_widths"].delete(0, tk.END)
            self.entries["step_widths"].insert(0, step_widths_str)
            widths_list = sorted([float(w) for w in widths], reverse=True)

        widths_list = sorted([w for w in widths_list if w < d], reverse=True)
        if len(widths_list) == 0:
            widths_list = [round(r * d) for r in ratios_map.get(9, [])]
            step_widths_str = ", ".join(map(str, widths_list))
            self.entries["step_widths"].delete(0, tk.END)
            self.entries["step_widths"].insert(0, step_widths_str)

        # 4. Calculate core steps heights and areas
        K_list = []
        H_list = []
        for i, L_i in enumerate(widths_list):
            H_i = math.sqrt(d**2 - L_i**2)
            H_list.append(H_i)
            if i == 0:
                K_i = H_i
            else:
                K_i = H_i - H_list[i-1]
            K_list.append(round(K_i, 2))

        areas = []
        for L_i, K_i in zip(widths_list, K_list):
            areas.append(round(L_i * K_i, 1))

        gross_core_area = sum(areas)
        net_core_area = gross_core_area * stack_factor

        Bm_actual = (Et * 1e6) / (4.44 * frequency * net_core_area)

        # 5. Calculate LV Winding
        lv_turns_layer_str = self.entries["lv_turns_layer"].get().strip()
        if not lv_turns_layer_str:
            lv_turns_layer = math.ceil(lv_turns / lv_layers) if lv_layers > 0 else 0
            self.entries["lv_turns_layer"].delete(0, tk.END)
            self.entries["lv_turns_layer"].insert(0, str(lv_turns_layer))
        else:
            try:
                lv_turns_layer = int(float(lv_turns_layer_str))
            except ValueError:
                lv_turns_layer = 38

        lv_ins_w = lv_bare_w + lv_covering + lv_strip_gap
        lv_ins_t = lv_bare_t + lv_covering + lv_strip_gap

        lv_turn_w = lv_place_w * lv_ins_w
        lv_turn_t = lv_place_d * lv_ins_t

        lv_no_pack_len = lv_turn_w * (lv_turns_layer + lv_extra_space)
        lv_packed_len = lv_no_pack_len + 2 * lv_end_packing

        lv_build_exact = lv_layers * lv_turn_t + (lv_layers - 1) * lv_inter_ins
        lv_build_rounded = math.ceil(lv_build_exact)

        # Conductor Area and Current Density (LV)
        # Corner radius correction of 0.86 mm² is standard for standard rectangular strip
        lv_corner_corr = 0.86
        lv_bare_area = (lv_bare_w * lv_bare_t) - lv_corner_corr
        lv_total_area = lv_place_w * lv_place_d * lv_bare_area
        
        # Currents calculation
        if num_phases == 1:
            I_line_lv = (kva * 1000.0) / lv_voltage
            I_ph_lv = I_line_lv
        else:
            I_line_lv = (kva * 1000.0) / (math.sqrt(3) * lv_voltage)
            I_ph_lv = I_line_lv if lv_conn == "Star" else I_line_lv / math.sqrt(3)
        lv_cd_actual = I_ph_lv / lv_total_area

        # 6. Calculate HV Winding
        hv_ins_d = hv_bare_d + hv_covering + hv_turn_gap
        
        # Phase turns ratio (instead of line ratio)
        ratio = hv_ph / lv_ph
        N1_calc = ratio * lv_turns
        N1_tap = N1_calc * (hv_tapping / 100.0)
        
        N1_calc_round = int(round(N1_calc))
        N1_tap_round = int(round(N1_tap))
        N1_total = N1_calc_round + N1_tap_round
        
        # Ensure N1_total is a multiple of hv_coils for balance
        if hv_coils > 0:
            if N1_total % hv_coils != 0:
                remainder = N1_total % hv_coils
                if remainder >= hv_coils / 2.0:
                    N1_total += (hv_coils - remainder)
                else:
                    N1_total -= remainder
        N1_total_round = int(N1_total)
        N1_tap_round = N1_total_round - N1_calc_round

        # Auto-calculate turns per layer if field is empty
        hv_turns_layer_str = self.entries["hv_turns_layer"].get().strip()
        if not hv_turns_layer_str:
            turns_per_coil = N1_total_round / hv_coils if hv_coils > 0 else N1_total_round
            hv_turns_layer = math.ceil(turns_per_coil / hv_layers) + 1 if hv_layers > 0 else 0
            self.entries["hv_turns_layer"].delete(0, tk.END)
            self.entries["hv_turns_layer"].insert(0, str(hv_turns_layer))
        else:
            try:
                hv_turns_layer = int(float(hv_turns_layer_str))
            except ValueError:
                hv_turns_layer = 53

        # Coil Dimensions
        hv_coil_len = hv_ins_d * hv_turns_layer
        hv_coil_len_rounded = math.ceil(hv_coil_len)

        hv_build_exact = (hv_ins_d + hv_inter_ins) * hv_layers
        hv_build_rounded = math.ceil(hv_build_exact)

        # Total HV winding length (including spacers)
        if hv_coils > 1:
            hv_axial_len = (hv_coils * hv_coil_len_rounded) + (hv_coils - 2) * gap_hv_coils + gap_hv_tap
        else:
            hv_axial_len = hv_coil_len_rounded
        hv_axial_len_rounded = math.ceil(hv_axial_len)

        # Core window height
        window_height_rounded = math.ceil(hv_axial_len + 2 * gap_yoke_hv)

        # Currents calculation (HV)
        if num_phases == 1:
            I_line_hv = (kva * 1000.0) / hv_voltage
            I_ph_hv = I_line_hv
        else:
            I_line_hv = (kva * 1000.0) / (math.sqrt(3) * hv_voltage)
            I_ph_hv = I_line_hv / math.sqrt(3) if hv_conn == "Delta" else I_line_hv
        hv_bare_area = (math.pi * (hv_bare_d ** 2)) / 4.0
        hv_cd_actual = I_ph_hv / hv_bare_area

        # 7. Calculate clearances & diameters (Table 5.9)
        r_core = d / 2.0

        r_lv_in = r_core + gap_core_lv
        d_lv_in = d + 2 * gap_core_lv

        r_lv_out = r_lv_in + lv_build_rounded
        d_lv_out = d_lv_in + 2 * lv_build_rounded

        r_hv_in = r_lv_out + gap_lv_hv
        d_hv_in = d_lv_out + 2 * gap_lv_hv

        r_hv_out = r_hv_in + hv_build_rounded
        d_hv_out = d_hv_in + 2 * hv_build_rounded

        limb_centre = d_hv_out + gap_phases

        # 8. Weight Estimations
        # Mean length of turns (mm)
        L_mt_lv = math.pi * (d_lv_in + d_lv_out) / 2.0
        L_mt_hv = math.pi * (d_hv_in + d_hv_out) / 2.0

        # Winding weights (kg) (density of copper = 8.89 g/cm³)
        # Mass = L_mt * turns * num_phases * area * density
        lv_cu_weight = L_mt_lv * lv_turns * num_phases * lv_total_area * 8.89e-6
        hv_cu_weight = L_mt_hv * N1_total_round * num_phases * hv_bare_area * 8.89e-6
        total_cu_weight = lv_cu_weight + hv_cu_weight

        # Core weight (kg) (density of CRGO steel = 7.65 g/cm³)
        # Volume:
        # For 3-phase: 3 limbs * An * Hw + 2 yokes * An * (2 * Limb_Centre + first_step_width)
        # For 1-phase: 2 limbs * An * Hw + 2 yokes * An * (Limb_Centre + first_step_width)
        if num_phases == 1:
            core_volume = (2.0 * net_core_area * window_height_rounded) + \
                          (2.0 * net_core_area * (limb_centre + widths_list[0]))
        else:
            core_volume = (3.0 * net_core_area * window_height_rounded) + \
                          (2.0 * net_core_area * (2.0 * limb_centre + widths_list[0]))
        core_weight = core_volume * 7.65e-6
        total_active_weight = total_cu_weight + core_weight

        # 9. Update Treeviews
        for item in self.tree_core.get_children():
            self.tree_core.delete(item)

        H_cum = 0.0
        for i, (L_i, K_i, A_i) in enumerate(zip(widths_list, K_list, areas)):
            H_cum += K_i
            self.tree_core.insert("", "end", values=(
                f"Step {i+1}",
                f"{L_i:.1f}",
                f"{H_cum:.2f}",
                f"{K_i:.2f}",
                f"{A_i:.1f}"
            ))
        self.tree_core.insert("", "end", values=(
            "TOTAL",
            "-",
            "-",
            f"K = {H_cum:.2f}",
            f"{gross_core_area:.1f}"
        ))

        for item in self.tree_coils.get_children():
            self.tree_coils.delete(item)

        self.tree_coils.insert("", "end", values=("Core Diameter", f"{r_core:.1f} x 2", f"{r_core:.1f}", "-", f"{d:.1f}"))
        self.tree_coils.insert("", "end", values=("Radial Gap (Core to LV)", f"+ {gap_core_lv:.1f}", f"{r_lv_in:.1f}", f"+ {gap_core_lv:.1f} x 2", f"{d_lv_in:.1f}"))
        self.tree_coils.insert("", "end", values=("LV Coil Inside Diameter", f"{r_lv_in:.1f} x 2", f"{r_lv_in:.1f}", "-", f"{d_lv_in:.1f}"))
        self.tree_coils.insert("", "end", values=("Radial Build of LV Coil", f"+ {lv_build_rounded:.1f}", f"{r_lv_out:.1f}", f"+ {lv_build_rounded:.1f} x 2", f"{d_lv_out:.1f}"))
        self.tree_coils.insert("", "end", values=("LV Coil Outside Diameter", f"{r_lv_out:.1f} x 2", f"{r_lv_out:.1f}", "-", f"{d_lv_out:.1f}"))
        self.tree_coils.insert("", "end", values=("Radial Gap (LV to HV)", f"+ {gap_lv_hv:.1f}", f"{r_hv_in:.1f}", f"+ {gap_lv_hv:.1f} x 2", f"{d_hv_in:.1f}"))
        self.tree_coils.insert("", "end", values=("HV Coil Inside Diameter", f"{r_hv_in:.1f} x 2", f"{r_hv_in:.1f}", "-", f"{d_hv_in:.1f}"))
        self.tree_coils.insert("", "end", values=("Radial Build of HV Coil", f"+ {hv_build_rounded:.1f}", f"{r_hv_out:.1f}", f"+ {hv_build_rounded:.1f} x 2", f"{d_hv_out:.1f}"))
        self.tree_coils.insert("", "end", values=("HV Coil Outside Diameter", f"{r_hv_out:.1f} x 2", f"{r_hv_out:.1f}", "-", f"{d_hv_out:.1f}"))
        self.tree_coils.insert("", "end", values=("Gap between HV limbs", "-", "-", f"+ {gap_phases:.1f}", f"{limb_centre:.1f}"))
        self.tree_coils.insert("", "end", values=("Core Limb Centre", "-", "-", "-", f"{limb_centre:.1f}"))
        self.tree_coils.insert("", "end", values=("HV Winding Length (Coils+Gaps)", "-", "-", "-", f"{hv_axial_len_rounded:.1f}"))
        self.tree_coils.insert("", "end", values=("Core Window Height (Hw)", "-", "-", "-", f"{window_height_rounded:.1f}"))

        # 10. Draw Cross-Section
        self._draw_cross_section(d, widths_list, K_list, d_lv_in, d_lv_out, d_hv_in, d_hv_out)

        # 11. Plot Parametric Analysis
        self._plot_parametric_charts()

        # 11a. Live formula-based design, losses, performance and labeled drawings.
        self.design_view.update_design({
            "kva": kva, "num_phases": num_phases,
            "hv_voltage": hv_voltage, "lv_voltage": lv_voltage,
            "hv_ph": hv_ph, "lv_ph": lv_ph, "hv_connection": hv_conn, "lv_connection": lv_conn,
            "frequency": frequency, "Et": Et, "actual_flux": Bm_actual,
            "core_diameter": d, "window_height": window_height_rounded,
            "limb_centre": limb_centre, "widths": list(widths_list), "stacks": list(K_list),
            "gross_area": gross_core_area, "net_area": net_core_area,
            "stack_factor": stack_factor, "round_factor": round_factor,
            "core_weight": core_weight,
            "lv_turns": lv_turns, "hv_turns": N1_total_round, "hv_normal_turns": N1_calc_round,
            "lv_id": d_lv_in, "lv_od": d_lv_out, "hv_id": d_hv_in, "hv_od": d_hv_out,
            "lv_build": lv_build_rounded, "hv_build": hv_build_rounded,
            "lv_mean_d": (d_lv_in + d_lv_out) / 2.0,
            "hv_mean_d": (d_hv_in + d_hv_out) / 2.0,
            "lv_area": lv_total_area, "hv_area": hv_bare_area,
            "lv_phase_current": I_ph_lv, "hv_phase_current": I_ph_hv,
            "lv_line_current": I_line_lv, "hv_line_current": I_line_hv,
            "lv_cd": lv_cd_actual, "hv_cd": hv_cd_actual,
            "lv_axial": lv_packed_len, "hv_axial": hv_axial_len_rounded,
            "hv_coil_length": hv_coil_len_rounded, "hv_coils": hv_coils,
            "gap_core_lv": gap_core_lv, "gap_lv_hv": gap_lv_hv,
            "gap_yoke_hv": gap_yoke_hv, "gap_hv_coils": gap_hv_coils,
            "gap_hv_tap": gap_hv_tap, "gap_phases": gap_phases,
            "resistivity": self._get_float("resistivity", 0.0345),
            "core_loss_16": self._get_float("core_loss_16", 1.0),
            "core_loss_b1": self._get_float("core_loss_b1", 1.6),
            "core_loss_18": self._get_float("core_loss_18", 1.9),
            "core_loss_b2": self._get_float("core_loss_b2", 1.8),
            "mag_va_16": self._get_float("mag_va_16", 1.6),
            "mag_va_b1": self._get_float("mag_va_b1", 1.6),
            "mag_va_18": self._get_float("mag_va_18", 7.0),
            "mag_va_b2": self._get_float("mag_va_b2", 1.8),
            "core_loss_extra_pct": self._get_float("core_loss_extra_pct", 25.0),
            "handling_extra_pct": self._get_float("handling_extra_pct", 200.0),
            "stray_w_per_kva": self._get_float("stray_w_per_kva", 1.0),
            "tank_end_clearance": self._get_float("tank_end_clearance", 25.0),
            "tank_side_clearance": self._get_float("tank_side_clearance", 40.0),
            "tank_bottom_clearance": self._get_float("tank_bottom_clearance", 40.0),
            "bottom_yoke_insulation": self._get_float("bottom_yoke_insulation", 5.0),
            "switch_base_gap": self._get_float("switch_base_gap", 20.0),
            "switch_height": self._get_float("switch_height", 90.0),
            "tank_cover_clearance": self._get_float("tank_cover_clearance", 40.0),
            "tank_dissipation": self._get_float("tank_dissipation", 500.0),
        })

        # 12. Draw realistic 3D transformer model
        self._draw_transformer_3d({
            "kva": kva,
            "num_phases": num_phases,
            "hv_voltage": hv_voltage,
            "lv_voltage": lv_voltage,
            "frequency": frequency,
            "flux_density": Bm_actual,
            "core_diameter": d,
            "window_height": window_height_rounded,
            "limb_centre": limb_centre,
            "lv_turns": lv_turns,
            "hv_turns": N1_total_round,
            "lv_outer": d_lv_out,
            "hv_outer": d_hv_out,
            "lv_current_density": lv_cd_actual,
            "hv_current_density": hv_cd_actual,
        })

        # 13. Render Design Output cards at bottom
        self._render_results_cards(Et, N1_total_round, N1_calc_round, d, gross_core_area, net_core_area, Bm_actual, lv_build_rounded, hv_build_rounded, d_hv_out, limb_centre, kva, hv_voltage, lv_voltage, lv_cd_actual, hv_cd_actual, window_height_rounded, core_weight, total_cu_weight, total_active_weight)

    def _draw_cross_section(self, d, L, K, D_LV_in, D_LV_out, D_HV_in, D_HV_out):
        self.ax_vis.clear()
        self.ax_vis.set_facecolor(self.theme["PANEL_BG"])
        self.fig_vis.patch.set_facecolor(self.theme["BG"])

        is_dark = (self.theme["name"] == "dark")
        
        # Color mapping based on theme
        hv_fill = "#4c1d1d" if is_dark else "#fadbd8"
        hv_edge = "#f87171" if is_dark else "#e74c3c"
        
        lv_fill = "#432014" if is_dark else "#fdebd0"
        lv_edge = "#fb923c" if is_dark else "#e67e22"
        
        core_fill = "#064e3b" if is_dark else "#e8f8f5"
        core_edge = "#34d399" if is_dark else "#1abc9c"
        
        step_fill = "#1d4ed8" if is_dark else "#3498db"
        step_edge = "#60a5fa" if is_dark else "#2980b9"

        # Draw HV Winding
        c_hv_out = patches.Circle((0, 0), D_HV_out / 2.0, facecolor=hv_fill, edgecolor=hv_edge, linewidth=1.2, label="HV Winding")
        self.ax_vis.add_patch(c_hv_out)

        c_hv_in = patches.Circle((0, 0), D_HV_in / 2.0, facecolor=self.theme["PANEL_BG"], edgecolor=hv_edge, linewidth=1.0, linestyle="--")
        self.ax_vis.add_patch(c_hv_in)

        # Draw LV Winding
        c_lv_out = patches.Circle((0, 0), D_LV_out / 2.0, facecolor=lv_fill, edgecolor=lv_edge, linewidth=1.2, label="LV Winding")
        self.ax_vis.add_patch(c_lv_out)

        c_lv_in = patches.Circle((0, 0), D_LV_in / 2.0, facecolor=self.theme["PANEL_BG"], edgecolor=lv_edge, linewidth=1.0, linestyle="--")
        self.ax_vis.add_patch(c_lv_in)

        # Draw Core circle
        c_core = patches.Circle((0, 0), d / 2.0, facecolor=core_fill, edgecolor=core_edge, linewidth=1.2, linestyle=":", label="Core Circle")
        self.ax_vis.add_patch(c_core)

        # Draw core steps
        if len(L) > 0 and len(K) == len(L):
            rect = patches.Rectangle((-L[0]/2.0, -K[0]/2.0), L[0], K[0], facecolor=step_fill, edgecolor=step_edge, linewidth=1.0, alpha=0.95, label="Core Steps")
            self.ax_vis.add_patch(rect)

            H_cum = K[0]
            for i in range(1, len(L)):
                rect_t = patches.Rectangle((-L[i]/2.0, H_cum/2.0), L[i], K[i]/2.0, facecolor=step_fill, edgecolor=step_edge, linewidth=1.0, alpha=0.95)
                self.ax_vis.add_patch(rect_t)

                rect_b = patches.Rectangle((-L[i]/2.0, -H_cum/2.0 - K[i]/2.0), L[i], K[i]/2.0, facecolor=step_fill, edgecolor=step_edge, linewidth=1.0, alpha=0.95)
                self.ax_vis.add_patch(rect_b)

                H_cum += K[i]

        limit = D_HV_out * 0.65
        self.ax_vis.set_xlim(-limit, limit)
        self.ax_vis.set_ylim(-limit, limit)
        self.ax_vis.set_aspect("equal")
        self.ax_vis.spines["top"].set_visible(False)
        self.ax_vis.spines["right"].set_visible(False)
        self.ax_vis.spines["left"].set_visible(False)
        self.ax_vis.spines["bottom"].set_visible(False)
        self.ax_vis.get_xaxis().set_visible(False)
        self.ax_vis.get_yaxis().set_visible(False)

        legend_elements = [
            patches.Patch(facecolor=step_fill, edgecolor=step_edge, label="Core Steps"),
            mlines.Line2D([0], [0], color=core_edge, linestyle=":", label=f"Core Diam. ({int(d)} mm)"),
            patches.Patch(facecolor=lv_fill, edgecolor=lv_edge, label=f"LV Winding ({int(D_LV_in)}-{int(D_LV_out)} mm)"),
            patches.Patch(facecolor=hv_fill, edgecolor=hv_edge, label=f"HV Winding ({int(D_HV_in)}-{int(D_HV_out)} mm)")
        ]
        self.ax_vis.legend(handles=legend_elements, loc="upper right", framealpha=0.9, fontsize=8,
                           facecolor=self.theme["PANEL_BG"], edgecolor=self.theme["BORDER"], labelcolor=self.theme["TEXT"])
        self.ax_vis.set_title("Transformer Cross-Section View", fontsize=11, fontweight="bold", color=self.theme["TEXT"])
        self.canvas_vis.draw()

    def _plot_parametric_charts(self):
        kva = self._get_float("kva", 100.0)
        hv = self._get_float("hv_voltage", 11000.0)
        lv = self._get_float("lv_voltage", 433.0)
        freq = self._get_float("frequency", 50.0)
        Bm = self._get_float("flux_density", 1.6)
        J = 2.5
        k = self.k_var.get()
        graph = self.graph_var.get()

        x, y, xlabel, ylabel = generate_data(graph, kva, hv, lv, freq, Bm, J, k)

        self._cur_x = x
        self._cur_y = y
        self._cur_xlabel = xlabel
        self._cur_ylabel = ylabel

        self.ax_charts.clear()
        self._style_ax(self.ax_charts)
        
        self.fig_charts.patch.set_facecolor(self.theme["BG"])

        self.ax_charts.plot(x, y, color=self.theme["ACCENT"], linewidth=2)
        self.ax_charts.fill_between(x, y, alpha=0.08, color=self.theme["ACCENT"])
        self.ax_charts.set_xlabel(xlabel, fontsize=9, color=self.theme["MUTED"])
        self.ax_charts.set_ylabel(ylabel, fontsize=9, color=self.theme["MUTED"])
        self.ax_charts.set_title(graph, fontsize=11, fontweight="bold", color=self.theme["TEXT"], pad=10)
        self.fig_charts.tight_layout(pad=2.0)

        self._hover_vline, = self.ax_charts.plot([], [], color=self.theme["MUTED"], linewidth=0.8, linestyle="--", alpha=0.7, zorder=4)
        self._hover_hline, = self.ax_charts.plot([], [], color=self.theme["MUTED"], linewidth=0.8, linestyle="--", alpha=0.7, zorder=4)
        self._hover_dot, = self.ax_charts.plot([], [], "o", color=self.theme["ACCENT"], markersize=7, zorder=5, markeredgecolor="white", markeredgewidth=1.5)
        self._hover_annot = self.ax_charts.annotate(
            "", xy=(0, 0), xytext=(14, 14),
            textcoords="offset points",
            bbox=dict(boxstyle="round,pad=0.5", facecolor=self.theme["ENTRY_BG"], edgecolor=self.theme["BORDER"], linewidth=1.2, alpha=0.95),
            fontsize=9, fontfamily="Consolas", color=self.theme["TEXT"], zorder=6, annotation_clip=False, visible=False
        )
        self.canvas_charts.draw()

    def _render_results_cards(self, Et, N1_total_round, N1_calc_round, d, gross_area, net_area, Bm_actual, lv_build, hv_build, d_hv_out, limb_centre, kva, hv_voltage, lv_voltage, lv_cd, hv_cd, window_height, core_weight, total_cu_weight, total_active_weight):
        for w in self.results_grid.winfo_children():
            w.destroy()

        num_phases = int(self._get_float("num_phases", 3.0))
        hv_conn = self.hv_conn_var.get()
        lv_conn = self.lv_conn_var.get()
        if num_phases == 1:
            hv_factor = 1.0
            lv_factor = 1.0
        else:
            hv_factor = math.sqrt(3) if hv_conn == "Star" else 1.0
            lv_factor = math.sqrt(3) if lv_conn == "Star" else 1.0
        hv_ph = hv_voltage / hv_factor
        lv_ph = lv_voltage / lv_factor
        ratio_ph = hv_ph / lv_ph

        results = [
            ("Turns Ratio (a)", f"{ratio_ph:.3f}", ""),
            ("HV Turns (N₁)", f"{N1_total_round}", "turns"),
            ("LV Turns (N₂)", f"{int(round(self._get_float('lv_turns', 76.0)))}", "turns"),
            ("Voltage per Turn (Et)", f"{Et:.3f}", "V/turn"),
            ("Designed Net Area (Ac)", f"{net_area:.1f}", "mm²"),
            ("Actual Flux Density (Bm)", f"{Bm_actual:.3f}", "T"),
            ("LV Current Density", f"{lv_cd:.3f}", "A/mm²"),
            ("HV Current Density", f"{hv_cd:.3f}", "A/mm²"),
            ("LV Coil Radial Build", f"{lv_build:.1f}", "mm"),
            ("HV Coil Radial Build", f"{hv_build:.1f}", "mm"),
            ("Core Window Height", f"{window_height:.1f}", "mm"),
            ("Core Limb Centre", f"{limb_centre:.1f}", "mm"),
            ("Core Weight", f"{core_weight:.1f}", "kg"),
            ("Copper Weight (Total)", f"{total_cu_weight:.1f}", "kg"),
            ("Total Active Weight", f"{total_active_weight:.1f}", "kg"),
        ]

        cols = 5
        for i, (label, value, unit) in enumerate(results):
            card = tk.Frame(self.results_grid, bg=self.theme["RESULT_BG"], relief="flat", bd=0, highlightbackground=self.theme["BORDER"], highlightthickness=1)
            card.grid(row=i // cols, column=i % cols, padx=5, pady=5, sticky="nsew")
            self.results_grid.columnconfigure(i % cols, weight=1)

            tk.Label(card, text=label, bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"], font=("Segoe UI", 8)).pack(anchor="w", padx=10, pady=(8, 0))

            val_row = tk.Frame(card, bg=self.theme["RESULT_BG"])
            val_row.pack(anchor="w", padx=10, pady=(2, 8))
            tk.Label(val_row, text=value, bg=self.theme["RESULT_BG"], fg=self.theme["RESULT_FG"], font=("Consolas", 13, "bold")).pack(side="left")
            if unit:
                tk.Label(val_row, text=f"  {unit}", bg=self.theme["RESULT_BG"], fg=self.theme["MUTED"], font=("Segoe UI", 8)).pack(side="left", pady=(4, 0))

    # ── Hover tooltip ─────────────────────────────────────────────────────────
    def _on_hover(self, event):
        if event.inaxes is not self.ax_charts:
            self._hide_hover()
            return
        if self._cur_x is None or len(self._cur_x) == 0:
            return

        idx = int(np.argmin(np.abs(self._cur_x - event.xdata)))
        hx  = self._cur_x[idx]
        hy  = self._cur_y[idx]

        xmin, xmax = self.ax_charts.get_xlim()
        ymin, ymax = self.ax_charts.get_ylim()

        self._hover_vline.set_data([hx, hx], [ymin, hy])
        self._hover_hline.set_data([xmin, hx], [hy, hy])
        self._hover_dot.set_data([hx], [hy])

        def fmt(v):
            if abs(v) == 0:
                return "0"
            if abs(v) >= 1000:
                return f"{v:,.1f}"
            if abs(v) < 0.01:
                return f"{v:.5f}"
            return f"{v:.4f}".rstrip("0").rstrip(".")

        xl = self._cur_xlabel.split("(")[0].strip()
        yl = self._cur_ylabel.split("(")[0].strip()

        def unit_of(label):
            if "(" in label:
                return label[label.index("(")+1 : label.index(")")]
            return ""

        xu = unit_of(self._cur_xlabel)
        yu = unit_of(self._cur_ylabel)

        txt  = f"{xl}\n  {fmt(hx)}  {xu}\n"
        txt += f"{yl}\n  {fmt(hy)}  {yu}"

        self._hover_annot.set_text(txt)
        self._hover_annot.xy = (hx, hy)
        self._hover_annot.set_visible(True)

        x_frac = (hx - xmin) / (xmax - xmin + 1e-12)
        y_frac = (hy - ymin) / (ymax - ymin + 1e-12)
        ox = -110 if x_frac > 0.72 else 14
        oy = -56  if y_frac > 0.72 else 14
        self._hover_annot.xytext = (ox, oy)

        self.canvas_charts.draw_idle()

    def _on_leave(self, event):
        self._hide_hover()

    def _hide_hover(self):
        if self._hover_annot is None:
            return
        self._hover_annot.set_visible(False)
        self._hover_dot.set_data([], [])
        self._hover_vline.set_data([], [])
        self._hover_hline.set_data([], [])
        self.canvas_charts.draw_idle()


# ── Entry Point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = TransformerApp()
    app.mainloop()
