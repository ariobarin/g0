"""Figure for thermo_bed_fem.py. Reads bed_thermo_metrics.json and bed_fields.npz (written by the solver, not in git), draws nothing that is not in them."""
import io
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Rectangle
from PIL import Image
from scipy.interpolate import RectBivariateSpline

import studio_style as S

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
M, D = json.loads((RES / "bed_thermo_metrics.json").read_text()), np.load(RES / "bed_fields.npz")
th, me = M["thermal"], M["mechanics"]
op, en = th["as_built_open_22C"], th["as_built_enclosed_45C"]
A, worst, R = me["A_rigid"], me["reduction"]["sliding_worst_um"], me["A_real_M3_screws"]
mmss = lambda s: f"{int(round(s)) // 60}:{int(round(s)) % 60:02d}"  # noqa: E731

fig = plt.figure(figsize=(20, 11.6))
fig.text(0.035, 0.945, "G0-300 heated bed: heat-up and thermal bow", fontsize=27, fontweight="semibold")
fig.text(0.035, 0.915, "3D transient finite volumes coupled to a von Kármán plate model. 310 × 310 × 3 mm 6061-T6, 220 W, with the magnet, PEI sheet and foam from the BOM.",
         fontsize=13, color=S.DIM)

# ---- 1 temperature map
ax = fig.add_axes([0.035, 0.315, 0.285, 0.285 * 20 / 11.6])
q = np.linspace(-155, 155, 621)
grow = lambda f: np.concatenate([f, f[-1:] + (f[-1:] - f[-2:-1]) / 2])  # noqa: E731   half a cell, out to the plate edge
Fe, xe = grow(grow(D["F"]).T).T, np.append(D["x"], 155.0)
full = np.concatenate([-xe[::-1], xe])                         # mirror the solved quarter, then a smooth spline
G = RectBivariateSpline(full, full, np.block([[Fe[::-1, ::-1], Fe[::-1]], [Fe[:, ::-1], Fe]]))(q, q)
im = ax.imshow(G.T, extent=[-155, 155, -155, 155], origin="lower", cmap=S.HEAT, interpolation="bilinear")
cs = ax.contour(q, q, G.T, levels=np.arange(np.ceil(G.min()), 100, 1), colors=S.BG, linewidths=0.8, alpha=0.55)
ax.clabel(cs, [v for v in cs.levels if v % 2 == 0], fmt="%.0f °C", fontsize=10.5, colors=S.BG)
ax.add_patch(Rectangle((-140, -140), 280, 280, fill=False, ec=S.TEXT, lw=1.0, alpha=0.75))
ax.text(0, -137.5, "280 mm heater", ha="center", va="bottom", fontsize=11, color=S.TEXT)
for sx in (-1, 1):
    for sy in (-1, 1):
        ax.add_patch(Circle((sx * 120, sy * 120), 2.6, fc=S.BG, ec=S.TEXT, lw=1.2))
S.title(ax, "Plate temperature, centre held at 100 °C", f"Open frame, 22 °C room. Corners run {op['hold_center_to_corner_dT_k']:.1f} K cooler", dy=0.052)
ax.set(xticks=[-150, 0, 150], yticks=[-150, 0, 150], xlabel="Distance from bed centre, mm")
ax.spines[:].set_visible(False)
cb = fig.colorbar(im, cax=fig.add_axes([0.328, 0.315, 0.007, 0.16]))
cb.outline.set_visible(False)
cb.ax.set_title("°C", fontsize=11, color=S.DIM, loc="left")
cb.ax.yaxis.set_major_locator(plt.MaxNLocator(4, integer=True))

# ---- 2 heat-up
ax = fig.add_axes([0.405, 0.315, 0.255, 0.285 * 20 / 11.6])
S.title(ax, "Heat-up at 220 W", "Thick line: plate centre. Thin line: plate corner", dy=0.052)
ax.axhline(100, color=S.LINE2, lw=1)
ax.text(8, 100.7, "100 °C target", fontsize=11, color=S.DIM, va="bottom")
for n, c in (("as_built_open_22C", S.AMBER), ("as_built_enclosed_45C", S.BLUE)):
    t = D[n + "_t"]
    ax.plot(t, D[n + "_Tc"], color=c, lw=3)
    ax.plot(t, D[n + "_Tk"], color=c, lw=1.4)
t1 = en["time_to_100C_s"]
ax.plot([t1], [99.5], "o", ms=10, color=S.BLUE, mec=S.BG, mew=2)
ax.annotate(f"{mmss(t1)} min", (t1, 99.5), (t1 - 6, 104.5), ha="center", fontsize=13, fontweight="semibold", color=S.TEXT)
ax.annotate(f"{op['T_center_600s_c']:.1f} °C at 10 min", (600, op["T_center_600s_c"]), (598, 63), ha="right", fontsize=13, fontweight="semibold", color=S.TEXT,
            arrowprops=dict(arrowstyle="-", color=S.LINE2, lw=1, shrinkB=6))
ax.plot([600], [op["T_center_600s_c"]], "o", ms=10, color=S.AMBER, mec=S.BG, mew=2, clip_on=False)
ax.text(14, 90, "45 °C enclosure", color=S.TEXT, fontsize=12.5, va="center")
ax.plot([14, 34], [86, 86], color=S.BLUE, lw=3)
ax.text(330, 34, "22 °C open room", color=S.TEXT, fontsize=12.5, va="center")
ax.plot([330, 350], [30, 30], color=S.AMBER, lw=3)
ax.set(xlim=(0, 600), ylim=(15, 112), xticks=range(0, 601, 120), yticks=range(20, 101, 20), xlabel="Time, min")
ax.set_xticklabels([f"{k}" for k in range(0, 11, 2)])
ax.set_yticklabels([f"{k} °C" for k in range(20, 101, 20)])
ax.grid(axis="y")
ax.set_axisbelow(True)
ax.spines["left"].set_visible(False)

# ---- 3 locked against sliding, one height scale
g = D["g"]
X, Y = np.meshgrid(g, g, indexing="ij")
zl = (-9.0, 6.0)
norm = plt.Normalize(-10, 5)


def surf(rect, w):
    a = fig.add_axes(rect, projection="3d", computed_zorder=False)
    a.set_facecolor((0, 0, 0, 0))
    a.plot_surface(X, Y, w, cmap=S.FLOW, norm=norm, rcount=125, ccount=125, linewidth=0, antialiased=False, shade=False)
    k = slice(None, None, 4)
    a.plot_wireframe(X[k, k], Y[k, k], w[k, k] + 0.02, color=S.BG, lw=0.45, alpha=0.55)
    a.set(xlim=(-155, 155), ylim=(-155, 155), zlim=zl)
    a.set_box_aspect((1, 1, 0.42), zoom=1.18)
    a.view_init(22, -60)
    a.set_axis_off()
    for c in a.collections:
        c.set_clip_on(False)
    return a


head = fig.add_axes([0.70, 0.315, 0.275, 0.285 * 20 / 11.6])
head.set_axis_off()
S.title(head, "Bow at 100 °C, same height scale", "Corners locked to a rigid frame, against 4.0 mm holes that slide", dy=0.052)
surf([0.685, 0.475, 0.32, 0.30], D["wA"])
surf([0.685, 0.225, 0.32, 0.30], D["wB"])
head.text(0.0, 0.985, f"{abs(A['center_vs_holes_um']):,.0f} µm", transform=head.transAxes, fontsize=24, fontweight="semibold", va="top")
head.text(0.0, 0.91, f"Locked. Buckles {me['A_rigid_buckling_dT_k'][0]:.0f} K above room temperature", transform=head.transAxes, fontsize=12, color=S.DIM, va="top")
head.text(0.0, 0.395, f"{worst:.1f} µm", transform=head.transAxes, fontsize=24, fontweight="semibold", va="top")
head.text(0.0, 0.32, f"Sliding. Each hole moves {me['B_sliding_hold']['hole_radial_slide_mm']:.2f} mm of its 0.50 mm clearance", transform=head.transAxes, fontsize=12, color=S.DIM, va="top")

# ---- figures that matter
fig.add_artist(plt.Line2D([0.035, 0.975], [0.222, 0.222], color=S.LINE, lw=1))
y = 0.14
S.stat(fig, 0.035, y, f"{en['hold_100C_power_w']:.0f} W / {op['hold_100C_power_w']:.0f} W", "to hold 100 °C, enclosed / open")
S.stat(fig, 0.235, y, f"{me['B_sliding_hold']['growth_across_310mm_mm']:.2f} mm", "growth across the 310 mm plate")
S.stat(fig, 0.405, y, f"{abs(R['center_vs_holes_um']):.0f} µm", "bow with real M3 countersunk screws:\nthe screws give way before the plate buckles")
S.stat(fig, 0.625, y, f"{R['elastic_bending_stress_mpa']:.0f} MPa", "elastic stress in those screws. Class 8.8 yields\nat 640 MPa: the reason for the 4.0 mm holes")
S.stat(fig, 0.845, y, f"{abs(M['verification']['worst_energy_error_pct']):.2f} %", "largest energy imbalance\nin any run")
out = RES / "g0_300_thermo_bed.webp"
buf = io.BytesIO()
fig.savefig(buf, format="png", dpi=360)                                    # drawn at twice the size, then reduced: clean edges on the 3D surfaces
im = Image.open(buf).convert("RGB")
im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(out, lossless=True, method=6)
