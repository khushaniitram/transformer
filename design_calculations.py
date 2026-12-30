"""Input-driven transformer design figures and performance calculations."""

import math
import tkinter as tk
from tkinter import ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Polygon, Rectangle


class TransformerDesignView(ttk.Frame):
    """Dimensioned 2D design views and performance based on the live UI inputs."""

    def __init__(self, parent, theme):
        super().__init__(parent)
        self.theme = theme
        self.data = None
        self._figures = []
        self._canvases = []
        self.style = ttk.Style(self)
        self.style.configure("Design.Treeview", rowheight=24, font=("Segoe UI", 9))
        self.style.configure("Design.Treeview.Heading", font=("Segoe UI", 9, "bold"))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=8, pady=8)
        self._build_summary()
        self._build_core_figures()
        self._build_plate_figures()
        self._build_winding_figures()
        self._build_tank_figures()
        self._build_performance()

    def _new_tab(self, title):
        tab = ttk.Frame(self.tabs)
        self.tabs.add(tab, text=title)
        return tab

    def _make_tree(self, parent, columns, headings, widths=None):
        tree = ttk.Treeview(parent, columns=columns, show="headings", style="Design.Treeview")
        for index, (column, heading) in enumerate(zip(columns, headings)):
            tree.heading(column, text=heading)
            tree.column(column, anchor="w" if index == 0 else "center",
                        width=widths[index] if widths else 160, stretch=True)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return tree

    def _set_tree(self, tree, rows):
        tree.delete(*tree.get_children())
        for row in rows:
            tree.insert("", "end", values=row)

    def _figure_tab(self, title, figsize=(12, 6)):
        tab = self._new_tab(title)
        fig = Figure(figsize=figsize, dpi=100, constrained_layout=True)
        fig.patch.set_facecolor(self.theme["BG"])
        canvas = FigureCanvasTkAgg(fig, master=tab)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        self._figures.append(fig)
        self._canvases.append(canvas)
        return fig, canvas

    def _build_summary(self):
        tab = self._new_tab("Design outputs")
        self.heading = tk.Label(tab, text="Transformer design", bg=self.theme["PANEL_BG"],
                                fg=self.theme["TEXT"], font=("Segoe UI", 11, "bold"), anchor="w")
        self.heading.pack(fill="x", padx=8, pady=(8, 4), ipady=8)
        self.output_tree = self._make_tree(tab, ("item", "value", "calculation"),
                                           ("Design item", "Calculated result", "Calculation / basis"),
                                           (280, 250, 450))

    def _build_core_figures(self):
        self.core_fig, self.core_canvas = self._figure_tab("Core geometry", (12, 6.2))

    def _build_plate_figures(self):
        self.plate_fig, self.plate_canvas = self._figure_tab("Core plate profiles", (12, 6.2))

    def _build_winding_figures(self):
        self.winding_fig, self.winding_canvas = self._figure_tab("Winding drawings", (12, 6.2))

    def _build_tank_figures(self):
        self.tank_fig, self.tank_canvas = self._figure_tab("Tank and cooling", (12, 6.0))

    def _build_performance(self):
        tab = self._new_tab("Losses and performance")
        self.performance_tree = self._make_tree(
            tab, ("item", "value", "basis"),
            ("Performance item", "Calculated result", "Formula / basis"),
            (300, 240, 420))
        self.performance_fig = Figure(figsize=(9, 3.6), dpi=100, constrained_layout=True)
        self.performance_fig.patch.set_facecolor(self.theme["BG"])
        self.performance_canvas = FigureCanvasTkAgg(self.performance_fig, master=tab)
        self.performance_canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        self._figures.append(self.performance_fig)
        self._canvases.append(self.performance_canvas)

    def refresh_theme(self, theme):
        self.theme = theme
        self.style.configure("Design.Treeview", background=theme["ENTRY_BG"],
                             fieldbackground=theme["ENTRY_BG"], foreground=theme["TEXT"])
        self.style.configure("Design.Treeview.Heading", background=theme["TREE_HEAD_BG"],
                             foreground=theme["TEXT"])
        if self.data:
            self.update_design(self.data)

    def _axis(self, ax, title):
        ax.set_title(title, fontsize=10, weight="bold", color=self.theme["TEXT"], pad=8)
        ax.set_facecolor(self.theme["BG"])
        ax.set_aspect("equal", adjustable="datalim")
        ax.axis("off")

    @staticmethod
    def _fmt(value, places=1):
        return f"{value:,.{places}f}"

    def update_design(self, design):
        """Refresh outputs and drawings using the latest values from the left panel."""
        self.data = dict(design)
        d = self.data
        p = self._calculate_performance(d)
        self.performance = p
        self.heading.configure(
            text=f"{d['kva']:,.1f} kVA | {d['hv_voltage']:,.0f}/{d['lv_voltage']:,.0f} V | "
                 f"{int(d['num_phases'])} phase | {d['frequency']:g} Hz")
        output_rows = [
            ("Phase voltage, HV / LV", f"{d['hv_ph']:,.2f} / {d['lv_ph']:,.2f} V", "Line voltage ÷ connection factor"),
            ("Voltage per turn", f"{d['Et']:.4f} V/turn", "LV phase voltage ÷ LV turns"),
            ("Core diameter / window", f"{d['core_diameter']:.1f} / {d['window_height']:.1f} mm", "Core and coil geometry from inputs"),
            ("Step widths", " / ".join(f"{v:g}" for v in d["widths"])+" mm", "Current step-width input"),
            ("Core stack / gross / net area", f"{sum(d['stacks']):.2f} mm / {d['gross_area']:.1f} / {d['net_area']:.1f} mm²", "Step geometry; net area = gross × stacking factor"),
            ("Flux density", f"{d['actual_flux']:.3f} T", "Eₜ × 10⁶ ÷ (4.44 f Aₙ)"),
            ("Limb centres / core mass", f"{d['limb_centre']:.1f} mm / {d['core_weight']:.2f} kg", "Coil geometry / core volume and density"),
            ("LV turns / conductor area", f"{d['lv_turns']:.0f} / {d['lv_area']:.2f} mm² per turn", "Turns, strip size and parallel placement"),
            ("HV turns / conductor area", f"{d['hv_turns']:.0f} / {d['hv_area']:.3f} mm² per turn", "Turns ratio and wire diameter"),
            ("LV / HV phase current", f"{d['lv_phase_current']:.2f} / {d['hv_phase_current']:.2f} A", "kVA, phases and winding connections"),
            ("LV / HV coil ID × OD", f"{d['lv_id']:.1f} × {d['lv_od']:.1f} / {d['hv_id']:.1f} × {d['hv_od']:.1f} mm", "Core gaps and radial builds"),
            ("LV / HV radial build", f"{d['lv_build']:.1f} / {d['hv_build']:.1f} mm", "Layer count, conductor build and insulation"),
            ("LV / HV current density", f"{d['lv_cd']:.3f} / {d['hv_cd']:.3f} A/mm²", "Phase current ÷ conductor area"),
            ("Tank inside L × W × H", f"{p['tank_l']:.0f} × {p['tank_w']:.0f} × {p['tank_h']:.0f} mm", "Active-part size and UI clearance inputs"),
        ]
        self._set_tree(self.output_tree, output_rows)
        performance_rows = [
            ("LV / HV resistance per phase", f"{p['r_lv']:.5f} / {p['r_hv']:.4f} Ω", "R = Lρ × 10⁻³ / A at selected temperature"),
            ("LV / HV winding I²R loss", f"{p['p_lv']:.1f} / {p['p_hv']:.1f} W", "phase count × Iphase² × Rphase"),
            ("Stray load loss / rated load loss", f"{p['p_stray']:.1f} / {p['p_load']:.1f} W", "UI stray coefficient + winding I²R"),
            ("No-load loss", f"{p['p_core']:.1f} W", "Core mass × material loss curve at actual flux"),
            ("Core loss at 112.5% voltage", f"{p['p_core_112']:.1f} W", "Same curve at 1.125 × actual flux"),
            ("No-load current at rated / 112.5% V", f"{p['i0_pct']:.2f}% / {p['i0_112_pct']:.2f}%", "Magnetising + active components"),
            ("Resistance / reactance / impedance", f"{p['r_pct']:.3f}% / {p['x_pct']:.3f}% / {p['z_pct']:.3f}%", "Load loss / kVA; leakage-reactance formula; vector sum"),
            ("Regulation at UPF / 0.8 lagging PF", f"{p['reg_1']:.2f}% / {p['reg_08']:.2f}%", "Approximate regulation equation"),
            ("Efficiency at rated load, UPF / 0.8 PF", f"{self._eff(1,1,p):.2f}% / {self._eff(1,.8,p):.2f}%", "Output ÷ (output + no-load + load loss)"),
            ("Maximum efficiency / load", f"{p['max_eff']:.2f}% / {p['max_load']*100:.1f}%", "Maximum when variable load loss = no-load loss"),
            ("Radiator area required", f"{p['rad_area']:.3f} m²", "Excess losses ÷ allowable tank-surface dissipation"),
        ]
        self._set_tree(self.performance_tree, performance_rows)
        self._draw_core()
        self._draw_plates()
        self._draw_windings()
        self._draw_tank()
        self._draw_performance()

    def _calculate_performance(self, d):
        phases = max(int(d["num_phases"]), 1)
        rho = max(d["resistivity"], 1e-9)
        lv_len = math.pi * (d["lv_id"] + d["lv_od"]) / 2.0 * d["lv_turns"]
        kva = d["kva"]
        hv_len = math.pi * (d["hv_id"] + d["hv_od"]) / 2.0 * d["hv_normal_turns"]
        r_lv = lv_len * rho * 1e-3 / max(d["lv_area"], 1e-9)
        r_hv = hv_len * rho * 1e-3 / max(d["hv_area"], 1e-9)
        p_lv = phases * d["lv_phase_current"] ** 2 * r_lv
        p_hv = phases * d["hv_phase_current"] ** 2 * r_hv
        p_stray = d["kva"] * d["stray_w_per_kva"]
        p_load = max(p_lv + p_hv + p_stray, 0.0)

        b16, b18 = max(d["core_loss_16"], 1e-6), max(d["core_loss_18"], 1e-6)
        b_loss_1 = max(d["core_loss_b1"], 1e-4)
        b_loss_2 = max(d["core_loss_b2"], b_loss_1 + 1e-4)
        exponent = math.log(b18 / b16) / math.log(b_loss_2 / b_loss_1) if b18 != b16 else 0.0
        core_loss_multiplier = 1.0 + max(d["core_loss_extra_pct"], 0.0) / 100.0
        p_core = d["core_weight"] * b16 * (max(d["actual_flux"], 1e-4) / b_loss_1) ** exponent * core_loss_multiplier
        p_core_112 = d["core_weight"] * b16 * (max(d["actual_flux"] * 1.125, 1e-4) / b_loss_1) ** exponent * core_loss_multiplier

        def no_load_current(flux, voltage_scale, loss):
            va16, va18 = max(d["mag_va_16"], 1e-6), max(d["mag_va_18"], 1e-6)
            b_va_1 = max(d["mag_va_b1"], 1e-4)
            b_va_2 = max(d["mag_va_b2"], b_va_1 + 1e-4)
            va_exp = math.log(va18 / va16) / math.log(b_va_2 / b_va_1) if va18 != va16 else 0.0
            va_kg = va16 * (max(flux, 1e-4) / b_va_1) ** va_exp
            v_phase = max(d["lv_ph"] * voltage_scale, 1e-6)
            im_base = va_kg * d["core_weight"] / (phases * v_phase)
            im = im_base * (1.0 + max(d["handling_extra_pct"], 0) / 100.0)
            ia = loss / (phases * v_phase)
            return math.sqrt(im * im + ia * ia)

        i0 = no_load_current(d["actual_flux"], 1.0, p_core)
        i0_112 = no_load_current(d["actual_flux"] * 1.125, 1.125, p_core_112)
        i0_pct = i0 / max(d["lv_line_current"], 1e-9) * 100
        i0_112_pct = i0_112 / max(d["lv_line_current"], 1e-9) * 100

        r_pct = p_load / max(d["kva"] * 1000.0, 1e-9) * 100.0
        mean_d = (d["lv_mean_d"] + d["hv_mean_d"]) / 2.0
        mean_axial = max((d["lv_axial"] + d["hv_axial"])/2.0, 1e-6)
        a = d["gap_lv_hv"] / 10.0
        b1, b2 = d["lv_build"] / 10.0, d["hv_build"] / 10.0
        # Leakage reactance relation with the geometry, turns, current and frequency.
        x_pct = (7.91 * d["frequency"] * d["lv_phase_current"] * d["lv_turns"]**2 * math.pi * mean_d /
                 max(d["lv_ph"] * mean_axial, 1e-9) * (a + (b1 + b2) / 3.0) * 1e-6)
        z_pct = math.hypot(r_pct, x_pct)

        def regulation(pf):
            pf = min(max(pf, 0.0), 1.0)
            sine = math.sqrt(max(0.0, 1.0 - pf * pf))
            first = r_pct * pf + x_pct * sine
            second = (x_pct * pf - r_pct * sine) ** 2 / 200.0
            return first + second

        reg_1 = regulation(1.0)
        reg_08 = regulation(0.8)

        tank_l = 2*d["limb_centre"] + d["hv_od"] + 2*d["tank_end_clearance"]
        tank_w = d["hv_od"] + 2*d["tank_side_clearance"]
        tank_h = (d["tank_bottom_clearance"] + d["bottom_yoke_insulation"] + d["window_height"] +
                  2*d["widths"][0] + d["switch_base_gap"] + d["switch_height"] + d["tank_cover_clearance"])
        area_tank = 2 * ((tank_l*tank_w + tank_l*tank_h + tank_w*tank_h) / 1e6)
        tank_area = area_tank
        total_rated_loss = p_core + p_load
        extra_rad_area = max(0.0, total_rated_loss/max(d["tank_dissipation"], 1e-9) - area_tank)
        rad_area = extra_rad_area
        max_load = math.sqrt(max(p_core, 0.0) / max(p_load, 1e-9))
        max_eff = self._eff(max_load, 1.0, {"p_core":p_core, "p_load":p_load, "kva":d["kva"]})
        return locals()

    @staticmethod
    def _eff(load, pf, p):
        kva = max(p.get("kva", 0), 0)
        output = kva * max(load, 0) * max(pf, 0)
        losses = p["p_core"] / 1000.0 + (max(load, 0) ** 2) * p["p_load"] / 1000.0
        return output / max(output + losses, 1e-12) * 100

    def _draw_core(self):
        d = self.data
        fig = self.core_fig
        fig.clear()
        ax = fig.add_subplot(1, 2, 1)
        self._axis(ax, "Core assembly and winding centres")
        phases = max(int(d["num_phases"]), 1)
        spacing = max(d["limb_centre"], d["core_diameter"] * 1.15)
        positions = [0] if phases == 1 else np.linspace(-spacing, spacing, phases)
        core_w = max(d["core_diameter"] * .36, 1)
        window = max(d["window_height"], 1)
        yoke = d["widths"][0]
        left = positions[0] - spacing/2 if phases > 1 else -spacing
        right = positions[-1] + spacing/2 if phases > 1 else spacing
        ax.add_patch(Rectangle((left, window/2), right-left, yoke,
                               facecolor="#8797a3", edgecolor="#334155"))
        ax.add_patch(Rectangle((left, -window/2-yoke), right-left, yoke,
                               facecolor="#8797a3", edgecolor="#334155"))
        for x in positions:
            ax.add_patch(Rectangle((x-core_w/2, -window/2), core_w, window,
                                   facecolor="#8797a3", edgecolor="#334155"))
            ax.add_patch(Rectangle((x-d["hv_od"]/2, -d["hv_axial"]/2), d["hv_od"], d["hv_axial"],
                                   fill=False, ec="#c2410c", lw=1.2))
            ax.add_patch(Rectangle((x-d["lv_od"]/2, -d["lv_axial"]/2), d["lv_od"], d["lv_axial"],
                                   fill=False, ec="#d97706", lw=1.2))
            ax.text(x, 0, f"Ø{d['core_diameter']:.0f}", ha="center", va="center", fontsize=7)
        if phases > 1:
            for a, b in zip(positions[:-1], positions[1:]):
                y = window/2 + yoke*.25
                ax.annotate("", (a, y), (b, y), arrowprops={"arrowstyle":"<->", "lw":.8})
                ax.text((a+b)/2, y+2, f"C/L {spacing:.0f}", ha="center", fontsize=7)
        ax.text(right+2, 0, f"Window {window:.0f} mm", rotation=90, va="center", fontsize=7)
        ax.set_xlim(left-yoke*.2, right+yoke*.5)
        ax.set_ylim(-window/2-yoke*1.35, window/2+yoke*1.35)

        ax2 = fig.add_subplot(1, 2, 2)
        self._axis(ax2, "Stepped core-limb section")
        scale = .42 / max(d["core_diameter"], 1)
        y = 0.0
        for index, (width, stack) in enumerate(zip(d["widths"], d["stacks"])):
            w, h = width*scale, stack*scale
            ax2.add_patch(Rectangle((-w/2, y), w, h, facecolor="#8797a3", edgecolor="#334155", lw=.7))
            ax2.text(0, y+h/2, str(index+1), ha="center", va="center", fontsize=6, color="#172033")
            y += h
        ax2.annotate("", (-.27, 0), (-.27, y), arrowprops={"arrowstyle":"<->", "lw":.8})
        ax2.text(-.31, y/2, f"{sum(d['stacks']):.2f} mm", rotation=90, ha="right", va="center", fontsize=7)
        label_count = len(d["widths"])
        ax2.text(.60, .98, "Step widths × stacks (mm)", transform=ax2.transAxes,
                 ha="left", va="top", fontsize=7, weight="bold")
        for index, (width, stack) in enumerate(zip(d["widths"], d["stacks"])):
            y_text = .90 - index * min(.075, .72 / max(label_count, 1))
            ax2.text(.60, y_text, f"{index+1}: {width:.0f} × {stack:.2f}",
                     transform=ax2.transAxes, ha="left", va="top", fontsize=7)
        ax2.set_xlim(-.36, .96)
        ax2.set_ylim(-.1, .56)
        self.core_canvas.draw_idle()

    def _draw_plates(self):
        d = self.data
        fig = self.plate_fig
        fig.clear()
        profiles = []
        for i, (width, stack) in enumerate(zip(d["widths"], d["stacks"])):
            length_a = d["window_height"] + 2*width
            length_b = d["window_height"] + width
            length_c = 2*d["limb_centre"] + width
            profiles.append((f"A{i+1} | side limb | {length_a:.0f} × {width:.0f} mm",
                             [(-width/2,0), (width/2,0), (width/2,length_a-width), (0,length_a), (-width/2,length_a-width)]))
            if i == 0:
                profiles.append((f"B1 | centre limb | {length_b:.0f} × {width:.0f} mm",
                                 [(-width/2,0), (width/2,0), (width/2,length_b-width/2), (0,length_b), (-width/2,length_b-width/2)]))
                profiles.append((f"C1 | yoke | {length_c:.0f} × {width:.0f} mm",
                                 [(-length_c/2,width/2), (-length_c/2+width/2,0), (-width/2,0), (0,width/2),
                                  (width/2,0), (length_c/2-width/2,0), (length_c/2,width/2)]))
        for index, (title, points) in enumerate(profiles[:4], start=1):
            ax = fig.add_subplot(2,2,index)
            self._axis(ax, title)
            ax.add_patch(Polygon(points, closed=True, facecolor="#8797a3", edgecolor="#334155", lw=1.3))
            xs, ys = zip(*points)
            ax.set_xlim(min(xs)-max(d["core_diameter"]*.1, 2), max(xs)+max(d["core_diameter"]*.22, 3))
            ax.set_ylim(min(ys)-max(d["core_diameter"]*.08, 2), max(ys)+max(d["core_diameter"]*.10, 3))
            ax.text((min(xs)+max(xs))/2, min(ys), f"Rolling direction | stack {sum(d['stacks']):.2f} mm",
                    ha="center", va="top", fontsize=7)
        self.plate_canvas.draw_idle()

    def _draw_windings(self):
        d = self.data
        fig = self.winding_fig
        fig.clear()
        ax = fig.add_subplot(1,2,1)
        self._axis(ax, "Radial winding section | all dimensions in mm")
        circles = [(d["core_diameter"]/2, "Core", "#64748b"),
                   (d["lv_id"]/2, f"LV ID {d['lv_id']:.0f}", "#2563eb"),
                   (d["lv_od"]/2, f"LV OD {d['lv_od']:.0f}", "#d97706"),
                   (d["hv_id"]/2, f"HV ID {d['hv_id']:.0f}", "#7c3aed"),
                   (d["hv_od"]/2, f"HV OD {d['hv_od']:.0f}", "#c2410c")]
        for radius, label, color in circles:
            ax.add_patch(Circle((0,0), max(radius, .1), fill=False, ec=color, lw=2))
            ax.text(radius*.72, radius*.72, label, fontsize=7, color=color,
                    bbox={"facecolor":self.theme["BG"], "edgecolor":"none", "alpha":.85, "pad":1})
        ax.annotate("", (-d["hv_od"]*.55, 0), (d["hv_od"]*.55,0), arrowprops={"arrowstyle":"<->", "lw":.8})
        ax.text(0, -d["hv_od"]*.62, f"HV OD {d['hv_od']:.1f} mm", ha="center", fontsize=8)
        gap_y = -d["hv_od"]*.42
        ax.text(0, gap_y, f"Core-LV {d['gap_core_lv']:.1f} | LV build {d['lv_build']:.1f} | "
                f"LV-HV {d['gap_lv_hv']:.1f} | HV build {d['hv_build']:.1f} mm", ha="center", fontsize=7)
        extent = max(d["hv_od"]*.72, 10)
        ax.set_xlim(-extent, extent)
        ax.set_ylim(-extent, extent)

        ax2 = fig.add_subplot(1,2,2)
        self._axis(ax2, "Axial coil arrangement | all dimensions in mm")
        count = max(1, int(d["hv_coils"]))
        coil_h = max(d["hv_coil_length"], 1)
        gaps = [d["gap_hv_coils"]]*(count-2) if count > 2 else []
        if count > 1:
            gaps.append(d["gap_hv_tap"])
        total_h = count*coil_h + sum(gaps)
        scale = 1.3/max(total_h,1)
        y = -total_h*scale/2
        for i in range(count):
            height = coil_h*scale
            ax2.add_patch(Rectangle((-.18,y),.36,height,facecolor="#d18a5b",edgecolor="#7c2d12",hatch="///"))
            ax2.text(0,y+height/2,f"HV coil {i+1}: {coil_h:.0f}",ha="center",va="center",fontsize=7)
            y += height
            if i < len(gaps):
                gh = gaps[i]*scale
                ax2.text(.28,y+gh/2,f"gap {gaps[i]:.0f}",va="center",fontsize=6)
                y += gh
        lv_h = max(d["lv_axial"], 1)*scale
        ax2.add_patch(Rectangle((.58,-lv_h/2),.20,lv_h,facecolor="#e6b953",edgecolor="#854d0e",hatch="\\\\"))
        ax2.text(.68,0,f"LV\n{d['lv_axial']:.0f}",ha="center",va="center",fontsize=7)
        ax2.text(0,-.82,f"HV total {total_h:.0f} | window {d['window_height']:.0f} | LV turns {d['lv_turns']:.0f} | HV turns {d['hv_turns']:.0f}",ha="center",fontsize=7)
        ax2.set_xlim(-.55,1.0)
        ax2.set_ylim(-.95,.95)
        self.winding_canvas.draw_idle()

    def _draw_tank(self):
        d, p = self.data, self.performance
        fig = self.tank_fig
        fig.clear()
        ax = fig.add_subplot(1,3,1)
        self._axis(ax,"Front elevation")
        l,h=d["limb_centre"],d["window_height"]
        tank_l,tank_h=p["tank_l"],p["tank_h"]
        # Use most of each square panel while preserving the tank's dimension ratio.
        scale=min(.90/max(tank_l,1), .90/max(tank_h,1))
        w=tank_l*scale
        hh=tank_h*scale
        ax.add_patch(Rectangle((-w/2,-hh/2),w,hh,fill=False,ec="#334155",lw=2))
        for x in ([-l,0,l] if int(d["num_phases"])==3 else [0]):
            xx=x*scale
            ax.add_patch(Rectangle((xx-d["core_diameter"]*scale*.18,-h*scale/2),
                                   d["core_diameter"]*scale*.36,h*scale,
                                   facecolor="#8797a3",edgecolor="#334155"))
            ax.add_patch(Rectangle((xx-d["hv_od"]*scale/2,-d["hv_axial"]*scale/2),
                                   d["hv_od"]*scale,d["hv_axial"]*scale,fill=False,ec="#c2410c"))
        ax.text(0,-hh*.58,f"L {tank_l:.0f} mm",ha="center",fontsize=7)
        ax.text(-w*.58,0,f"H {tank_h:.0f} mm",rotation=90,ha="center",fontsize=7)
        ax.set_xlim(-.62,.62)
        ax.set_ylim(-.62,.62)

        ax2=fig.add_subplot(1,3,2)
        self._axis(ax2,"Plan view")
        plan_scale=min(.90/max(tank_l,1), .78/max(p["tank_w"],1))
        plan_l=tank_l*plan_scale
        bw=p["tank_w"]*plan_scale
        ax2.add_patch(Rectangle((-plan_l/2,-bw/2),plan_l,bw,fill=False,ec="#334155",lw=2))
        positions=[-l,0,l] if int(d["num_phases"])==3 else [0]
        for x in positions:
            ax2.add_patch(Circle((x*plan_scale,0),max(d["hv_od"]*plan_scale/2,0.01),fill=False,ec="#c2410c",lw=1.5))
        ax2.text(0,-.48,f"Inside {tank_l:.0f} × {p['tank_w']:.0f} mm",ha="center",fontsize=7)
        ax2.text(0,.48,f"End {d['tank_end_clearance']:.0f} | side {d['tank_side_clearance']:.0f} mm",ha="center",fontsize=6.5)
        ax2.set_xlim(-.62,.62)
        ax2.set_ylim(-.62,.62)

        ax3=fig.add_subplot(1,3,3)
        self._axis(ax3,"Cooling surface requirement")
        ax3.add_patch(Rectangle((-.35,-.5),.7,1,facecolor="#8797a3",edgecolor="#334155"))
        for x in np.linspace(.48,.82,6):
            ax3.add_patch(Rectangle((x,-.40),.045,.80,facecolor="#aab6bd",edgecolor="#52616b",lw=.6))
        ax3.text(0,-.62,f"Tank surface {p['tank_area']:.2f} m²",ha="center",fontsize=7)
        ax3.text(.64,.52,f"Radiator area\n{p['rad_area']:.2f} m²",ha="center",fontsize=7)
        fig.suptitle(f"Tank inside dimensions: {tank_l:.0f} × {p['tank_w']:.0f} × {tank_h:.0f} mm",
                     color=self.theme["TEXT"], weight="bold", y=.955)
        self.tank_canvas.draw_idle()

    def _draw_performance(self):
        d,p=self.data,self.performance
        fig=self.performance_fig
        fig.clear()
        ax=fig.add_subplot(111)
        ax.set_facecolor(self.theme["PANEL_BG"])
        loads=np.linspace(.05,1.0,96)
        for pf,color,label in ((1.0,"#2563eb","UPF"),(.8,"#c2410c","0.8 lagging PF")):
            ys=[self._eff(float(load),pf,p) for load in loads]
            ax.plot(loads*100,ys,color=color,lw=2,label=label)
        ax.axvline(p["max_load"]*100,color="#64748b",ls="--",lw=1,label=f"Peak at {p['max_load']*100:.1f}%")
        ax.set_title("Efficiency versus load",color=self.theme["TEXT"])
        ax.set_xlabel("Load (%)",color=self.theme["MUTED"])
        ax.set_ylabel("Efficiency (%)",color=self.theme["MUTED"])
        ax.tick_params(colors=self.theme["MUTED"])
        ax.grid(True,color=self.theme["BORDER"],alpha=.8)
        ax.legend(loc="lower right",fontsize=8)
        self.performance_canvas.draw_idle()
