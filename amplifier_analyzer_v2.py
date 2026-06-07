import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class AmplifierAnalyzer:
    def __init__(self, root):
        self.root = root
        self.root.title("Class-A Amplifier Analyzer")
        self.root.geometry("1100x700")

        left = ttk.Frame(root, padding=10)
        left.pack(side="left", fill="y")

        right = ttk.Frame(root, padding=10)
        right.pack(side="right", fill="both", expand=True)

        self.vars = {}
        # FIX 6: Changed defaults from "0" to sensible placeholder values
        # to avoid immediate division-by-zero on first Analyze click.
        defaults = {
            "VCC (V)":  "12",
            "R1 (kΩ)":  "47",
            "R2 (kΩ)":  "10",
            "RC (kΩ)":  "2.2",
            "RE (kΩ)":  "1",
            "Beta":     "200",
        }
        # Internal keys (no units) used when reading values
        self.keys = ["VCC (V)", "R1 (kΩ)", "R2 (kΩ)", "RC (kΩ)", "RE (kΩ)", "Beta"]

        row = 0
        for k in self.keys:
            ttk.Label(left, text=k).grid(row=row, column=0, sticky="w")
            self.vars[k] = tk.StringVar(value=defaults[k])
            ttk.Entry(left, textvariable=self.vars[k], width=15).grid(row=row, column=1)
            row += 1

        self.type_var = tk.StringVar(value="NPN")
        ttk.Label(left, text="Transistor").grid(row=row, column=0)
        ttk.Combobox(left, textvariable=self.type_var,
                     values=["NPN", "PNP"], width=12).grid(row=row, column=1)
        row += 1

        ttk.Button(left, text="Analyze",   command=self.analyze).grid(row=row, column=0, pady=10)
        ttk.Button(left, text="Save Plot", command=self.save_plot).grid(row=row, column=1, pady=10)
        row += 1

        self.result = tk.Text(left, width=42, height=25)
        self.result.grid(row=row, column=0, columnspan=2)

        self.fig, self.ax = plt.subplots(figsize=(7, 5))
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # Navigation toolbar — gives zoom, pan, home, back/forward, save
        self.toolbar = NavigationToolbar2Tk(self.canvas, right)
        self.toolbar.update()

    def analyze(self):
        try:
            VCC  = float(self.vars["VCC (V)"].get())
            R1   = float(self.vars["R1 (kΩ)"].get()) * 1e3   # convert kΩ → Ω
            R2   = float(self.vars["R2 (kΩ)"].get()) * 1e3
            RC   = float(self.vars["RC (kΩ)"].get()) * 1e3
            RE   = float(self.vars["RE (kΩ)"].get()) * 1e3
            beta = float(self.vars["Beta"].get())

            # FIX 7: Beta default is now "100" so this never crashes on startup.

            is_pnp = self.type_var.get() == "PNP"

            # Voltage divider base voltage
            VB = VCC * R2 / (R1 + R2)

            # FIX 1: VBE sign depends on transistor polarity
            VBE = 0.7
            if is_pnp:
                # For PNP: emitter is above base
                VE = VB + VBE          # emitter voltage > base voltage
                IE = (VCC - VE) / RE   # current flows from VCC into emitter
            else:
                VE = VB - VBE          # NPN: emitter below base
                IE = VE / RE

            # FIX 2: IC ≠ IE; correct relation via beta
            IB = IE / (beta + 1)
            IC = beta * IB             # IC = beta/(beta+1) * IE

            if is_pnp:
                VC  = IC * RC          # PNP: collector pulls toward GND through RC
                VCE = VE - VC          # VEC for PNP (magnitude)
            else:
                VC  = VCC - IC * RC
                VCE = VC - VE

            # FIX 8: re should be based on IC (small-signal emitter resistance)
            VT  = 0.026               # thermal voltage at room temp
            re  = VT / IC if IC > 0 else 1e6

            Av_bypass    = -RC / re
            Av_no_bypass = -RC / (RE + re)

            # Saturation current (now displayed)
            Ic_sat = VCC / (RC + RE)

            self.result.delete("1.0", tk.END)
            self.result.insert(tk.END, "===== BIAS RESULTS =====\n")
            self.result.insert(tk.END, f"VB   = {VB:.3f} V\n")
            self.result.insert(tk.END, f"VE   = {VE:.3f} V\n")
            self.result.insert(tk.END, f"IB   = {IB*1e6:.3f} µA\n")
            self.result.insert(tk.END, f"IC   = {IC*1e3:.3f} mA\n")
            self.result.insert(tk.END, f"VC   = {VC:.3f} V\n")
            self.result.insert(tk.END, f"VCE  = {VCE:.3f} V\n\n")

            self.result.insert(tk.END, "===== GAIN =====\n")
            self.result.insert(tk.END, f"re              = {re:.2f} Ω\n")
            self.result.insert(tk.END, f"Av (Bypassed RE)= {Av_bypass:.2f}\n")
            self.result.insert(tk.END, f"Av (No Bypass)  = {Av_no_bypass:.2f}\n\n")

            # FIX 5: Ic_sat is now shown in results
            self.result.insert(tk.END, "===== Q POINT =====\n")
            self.result.insert(tk.END, f"Q   = ({VCE:.3f} V, {IC*1e3:.3f} mA)\n")
            self.result.insert(tk.END, f"Ic_sat = {Ic_sat*1e3:.3f} mA\n")
            self.result.insert(tk.END, f"Vce_off= {VCC:.3f} V\n")

            # Region check
            if 0 < VCE < VCC and IC > 0:
                region = "Active (correct biasing)"
            elif VCE <= 0.2:
                region = "⚠ Saturation"
            else:
                region = "⚠ Cutoff"
            self.result.insert(tk.END, f"Region: {region}\n")

            # ── Plot ──────────────────────────────────────────────────────────
            self.ax.clear()

            vce = np.linspace(0, VCC, 300)

            # DC load line: from (0, Ic_sat) to (VCC, 0)
            ic_load = (VCC - vce) / (RC + RE) * 1e3
            self.ax.plot(vce, ic_load, "b-", label="DC Load Line", linewidth=2)

            # FIX 3: AC load line — correct slope through Q-point
            # For no external load: AC load = RC (RE bypassed by capacitor)
            # Slope = -1/RC  (in mA/V → -1000/RC)
            ac_slope = -1e3 / RC           # mA per V
            ic_ac = IC * 1e3 + ac_slope * (vce - VCE)
            # Clip to positive IC only
            mask = ic_ac >= 0
            self.ax.plot(vce[mask], ic_ac[mask], "g--",
                         label="AC Load Line (RE bypassed)", linewidth=1.5)

            # IB curves — each in a distinct color, labeled with IB value
            num_curves = 7
            ib_steps = np.linspace(IB * 0.2, IB * 2.4, num_curves)
            colors = ["#e41a1c", "#ff7f00", "#f0c320", "#4daf4a",
                      "#377eb8", "#984ea3", "#a65628"]
            Va = 100  # Early voltage approximation (V)
            for ib_step, color in zip(ib_steps, colors):
                ic_curve = beta * ib_step * (1 - np.exp(-vce / Va)) * 1e3
                label = f"IB = {ib_step*1e6:.1f} µA"
                self.ax.plot(vce, ic_curve, color=color, alpha=0.85,
                             linewidth=1.4, label=label)

            # Q-point marker
            self.ax.plot(VCE, IC * 1e3, "ro", markersize=9,
                         zorder=5, label=f"Q ({VCE:.2f} V, {IC*1e3:.2f} mA)")

            x_max  = VCC * 1.05
            y_max  = Ic_sat * 1e3 * 1.2
            sat_vce = 0.2          # typical saturation boundary (V)

            # ── Region shading ────────────────────────────────────────────
            # Saturation: VCE < ~0.2 V  → red
            self.ax.axvspan(0, sat_vce, color="red", alpha=0.10,
                            label="Saturation region")

            # Cutoff: IC ≈ 0 (below lowest IB curve) → blue band at bottom
            cutoff_ic_max = beta * ib_steps[0] * 1e3 * 0.5  # half of lowest curve
            cutoff_ic_max = max(cutoff_ic_max, y_max * 0.06)
            self.ax.axhspan(0, cutoff_ic_max, color="blue", alpha=0.08,
                            label="Cutoff region")

            # Active: the remaining area → green
            self.ax.fill_betweenx([cutoff_ic_max, y_max],
                                  sat_vce, x_max,
                                  color="green", alpha=0.07,
                                  label="Active region")

            # Region text labels (placed inside each zone)
            self.ax.text(sat_vce / 2, y_max * 0.55, "SAT",
                         color="red",   fontsize=9, fontweight="bold",
                         ha="center", va="center", rotation=90, alpha=0.6)
            self.ax.text(VCC * 0.55, cutoff_ic_max / 2, "CUTOFF",
                         color="blue",  fontsize=9, fontweight="bold",
                         ha="center", va="center", alpha=0.6)
            self.ax.text(VCC * 0.55, y_max * 0.55, "ACTIVE",
                         color="green", fontsize=9, fontweight="bold",
                         ha="center", va="center", alpha=0.6)

            self.ax.set_xlim(0, x_max)
            self.ax.set_ylim(0, y_max)
            self.ax.set_title(
                f"Class-A Amplifier Analysis ({self.type_var.get()})")
            self.ax.set_xlabel("VCE (V)")
            self.ax.set_ylabel("IC (mA)")
            self.ax.grid(True, linestyle="--", alpha=0.5)
            self.ax.legend(fontsize=7, loc="upper right", framealpha=0.85)

            self.canvas.draw()

        except ZeroDivisionError:
            messagebox.showerror("Error",
                "Division by zero — check that R1, R2, RC, RE and Beta are all non-zero.")
        except ValueError as e:
            messagebox.showerror("Input Error", f"Invalid number: {e}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def save_plot(self):
        file = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("All Files", "*.*")]
        )
        if file:
            self.fig.savefig(file, dpi=300)
            messagebox.showinfo("Saved", f"Plot saved to:\n{file}")


root = tk.Tk()
app = AmplifierAnalyzer(root)
root.mainloop()