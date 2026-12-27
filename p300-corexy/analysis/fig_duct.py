"""Figure for duct_cfd_lbm.py. Reads duct_cfd_metrics.json, duct_fields.npz (written by the solver, not in git) and the CAD section."""
import io
import json
import sys
from pathlib import Path

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Polygon, Rectangle
from PIL import Image

import studio_style as S

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
M, D = json.loads((RES / "duct_cfd_metrics.json").read_text()), np.load(RES / "duct_fields.npz")
SEC = json.loads((HERE / "duct_section.json").read_text())["parts"]
U, R, sw = M["flow"]["jet_speed_m_s"], M["recommendation"], M["sweep"]
cad, new = M["cad"], M["recommended"]
halo = [pe.withStroke(linewidth=3, foreground=S.BG)]
VMAX = 16.0

fig = plt.figure(figsize=(20, 12.4))
fig.text(0.035, 0.95, "G0-300 part-cooling duct: where the air goes", fontsize=27, fontweight="semibold")
fig.text(0.035, 0.922, f"2D Navier-Stokes by lattice Boltzmann, on the CAD section through the nozzle axis. Jet {U:.0f} m/s (assumed), Re {M['flow']['reynolds_mouth_height']:,.0f}, time-averaged.",
         fontsize=13, color=S.DIM)

X0, X1, Z0, Z1 = -12.5, 20.4, -3.0, 13.0
PW = 0.452
PH = PW * 20 / 12.4 * (Z1 - Z0 + 1) / (X1 - X0)


def panel(x, tag, head, sub, r):
    ax = fig.add_axes([x, 0.452, PW, PH])
    s, z, u, v, sp = (D[f"{tag}_{k}"] for k in ("s", "z", "u", "v", "sp"))
    speed = np.hypot(u, v) * U
    im = ax.imshow(np.ma.masked_invalid(speed), extent=[s[0] - (s[1] - s[0]) / 2, s[-1] + (s[1] - s[0]) / 2, z[0] - (z[1] - z[0]) / 2, z[-1] + (z[1] - z[0]) / 2],
                   origin="lower", cmap=S.FLOW, vmin=0, vmax=VMAX, interpolation="bilinear")
    gs, gz = np.arange(X0, X1, 0.2), np.arange(Z0 + 0.1, Z1, 0.2)
    i, j = np.searchsorted(s, gs).clip(0, len(s) - 1), np.searchsorted(z, gz).clip(0, len(z) - 1)
    uu, vv = u[np.ix_(j, i)], v[np.ix_(j, i)]
    lw = 0.45 + 0.9 * np.clip(np.nan_to_num(np.hypot(uu, vv)), 0, 1)
    ax.streamplot(gs, gz, np.ma.masked_invalid(uu), np.ma.masked_invalid(vv), density=(3.4, 1.9), color=(0.886, 0.91, 0.94, 0.42), linewidth=lw, arrowsize=0.7, broken_streamlines=True)
    ax.add_patch(Rectangle((X0, Z0 - 1), X1 - X0, 1.0, fc="#1b212a", ec="none", clip_on=False))
    skin = {"backplate": "#1b212a", "heatbreak": "#5b4a35", "ceramic_heater": "#3a3f49", "silicone_sock": "#b5483a", "nozzle": "#b98a34"}
    for n in ("backplate", "heatbreak", "ceramic_heater", "silicone_sock", "nozzle"):
        for ring in SEC[n]:
            ax.add_patch(Polygon(ring[0], fc=skin[n], ec=S.BG, lw=0.8))
    ax.add_patch(Rectangle((-0.96, 2.6), 1.92, 14, fc="#7d6230", ec="none"))
    ax.add_patch(Rectangle((-0.2, 0), 0.4, 2.7, fc="#7d6230", ec="none"))
    ax.add_patch(Rectangle((22.4, 8.9), 5, 12, fc=skin["backplate"], ec="none"))
    ax.add_patch(Polygon(D[f"{tag}_duct"], fc="#33506b", ec=S.BG, lw=0.8))
    a, b, c, d = M["geometry"]["print_zone_s_z_mm"]
    ax.add_patch(Rectangle((a, c), b - a, d - c, fill=False, ec=S.TEXT, lw=1.6))
    ax.set(xlim=(X0, X1), ylim=(Z0 - 1, Z1), aspect="equal")
    ax.set_axis_off()
    kw = dict(fontsize=11.5, color=S.TEXT, ha="center", va="center")
    ax.text(-7.55, 10, "sock", rotation=90, **kw)
    ax.text(-4.6, 10.6, "heater", **kw)
    ax.text(18.2, 2.52, "duct", **{**kw, "fontsize": 10.5})
    ax.text(16.8, 11.0, "backplate", **{**kw, "color": S.DIM})
    ax.text((a + b) / 2, Z0 - 0.52, f"print zone  {r['zone_mean_velocity'] * U:.1f} m/s", **{**kw, "fontsize": 13, "fontweight": "semibold"})
    ax.plot([0, 0], [c, Z0], color=S.TEXT, lw=1)
    S.title(ax, head, sub, dy=0.062)
    return ax, im


th, dth = R["lip_angle_deg"], R["delta_theta_deg"]
_, im = panel(0.035, "cad", f"Current duct, exit {cad['lip_angle_deg']:.0f}° down", f"{100 * M['straight_rays']['cad']['sock']:.0f} % of straight rays hit the heater sock", cad)
panel(0.513, "new", f"Lip bent to {th:.0f}° down", "Same 4.05 mm opening. Roof wedge added, floor cut back", new)
cb = fig.colorbar(im, cax=fig.add_axes([0.765, 0.935, 0.2, 0.011]), orientation="horizontal")
cb.outline.set_visible(False)
cb.set_ticks([0, 4, 8, 12, VMAX])
cb.ax.set_xticklabels(["0", "4", "8", "12", f"{VMAX:.0f} m/s"])
fig.text(0.757, 0.9405, "Air speed", fontsize=11.5, color=S.DIM, ha="right", va="center")

# ---- sweep
an = np.array([r["lip_angle_deg"] for r in sw])


def axes(rect, head, sub):
    ax = fig.add_axes(rect)
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.set(xlim=(0, an[-1] + 2), xticks=range(0, 76, 15)[: 1 + int(an[-1] // 15)])
    ax.xaxis.set_major_formatter(lambda t, _: f"{t:.0f}°")
    S.title(ax, head, sub, dy=0.115)
    ax.tick_params(axis="x", pad=9)
    ax.set_xlabel("Lip angle below horizontal")
    return ax


def dots(ax, y, up):
    for k, c, label, off in ((0, S.AMBER, "current", up[0]), (int(np.argmin(abs(an - th))), S.TEAL, f"{th:.0f}°", up[1])):
        ax.plot(an[k], y[k], "o", ms=11, color=c, mec=S.BG, mew=2, zorder=5)
        ax.annotate(label, (an[k], y[k]), off, textcoords="offset points", fontsize=12.5, fontweight="semibold", color=S.TEXT, ha="left" if k == 0 else "center", va="center", path_effects=halo)


g = lambda k: np.array([r[k] for r in sw])  # noqa: E731
a1 = axes([0.062, 0.085, 0.265, 0.215], "Air speed in the print zone", "1.5 mm below the nozzle tip. Bands: ± 2 standard errors")
for k, c in (("zone_mean_velocity", S.BLUE), ("zone_velocity_equal_supply", S.TEAL)):
    y, e = g(k) * U, 2 * g("zone_velocity_std_error" if k == "zone_mean_velocity" else k + "_std_error") * U
    a1.fill_between(an, y - e, y + e, color=c, alpha=0.18, lw=0)
    a1.plot(an, y, color=c, lw=2.4, label={"zone_mean_velocity": "same air flow", "zone_velocity_equal_supply": "same blower pressure"}[k])
a1.set_ylim(8, 16)
a1.yaxis.set_major_locator(plt.MultipleLocator(2))
a1.yaxis.set_major_formatter(lambda v, _: f"{v:g} m/s")
a1.legend(loc="upper left", frameon=False, fontsize=12, labelcolor=S.TEXT, handlelength=1.6)
dots(a1, g("zone_velocity_equal_supply") * U, ((9, -17), (0, -19)))

a2 = axes([0.392, 0.085, 0.265, 0.215], "Air blown up along the heater sock", "Share of the jet that turns up between sock and duct")
y = 100 * g("flow_turned_up_along_sock")
a2.plot(an, y, color=S.TEAL, lw=2.4)
a2.set_ylim(-9, 55)
a2.yaxis.set_major_locator(plt.MultipleLocator(25))
a2.yaxis.set_major_formatter(lambda v, _: f"{v:g} %")
dots(a2, y, ((10, 13), (0, 18)))

# ---- result
x = 0.715
up = [100 * v for v in R["flow_turned_up_along_sock"]]
S.stat(fig, x, 0.27, f"+{dth:.0f}°", "change to the exit angle\nof toolhead_part_duct")
S.stat(fig, x + 0.14, 0.27, f"{up[0]:.0f} to {max(up[1], 0):.0f} %", "of the jet blown up along\nthe heater sock")
S.stat(fig, x, 0.145, f"{R['print_zone_velocity_equal_supply_change_pct']:+.0f} %", "print-zone air speed\nat the same blower pressure")
S.stat(fig, x + 0.14, 0.145, f"{R['print_zone_velocity_change_pct']:+.0f} %", "print-zone air speed\nat the same air flow")
fig.text(x, 0.024, "A flat slice: real air can also slip round the sock sideways.\nIf the two jets meet head-on instead, the 60° lip blows more\nair on the sock, not less. Test a printed duct first.", fontsize=11.5, color=S.TEXT, va="bottom", linespacing=1.45)

out = Path(sys.argv[1]) if len(sys.argv) > 1 else RES / "g0_300_duct_cfd.webp"
buf = io.BytesIO()
fig.savefig(buf, format="png", dpi=360)
im = Image.open(buf).convert("RGB")
im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(out, lossless=True, method=6)
