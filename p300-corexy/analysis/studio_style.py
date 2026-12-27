"""Dark studio look shared by both figures. Colours are the tokens of g0.ariobarin.com."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BG, PANEL, LINE, LINE2 = "#0a0c10", "#0f1217", "#1e242e", "#2c3542"
TEXT, DIM = "#e2e8f0", "#98a3b3"
TEAL, AMBER, BLUE, RED = "#00ae8d", "#c98500", "#3987e5", "#e5644e"

# one-hue ramps, dark (low) to light (high), starting near the page colour
HEAT = LinearSegmentedColormap.from_list("heat", ["#1c130b", "#4a2a0c", "#84480b", "#c1700f", "#eba03a", "#ffdca0"])
FLOW = LinearSegmentedColormap.from_list("flow", ["#0a0c10", "#07302f", "#04594f", "#00866f", "#1fb898", "#8fecd3", "#f0fffa"])

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 12, "text.color": TEXT, "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": DIM,
    "axes.edgecolor": LINE2, "axes.facecolor": BG, "figure.facecolor": BG, "savefig.facecolor": BG, "axes.linewidth": 0.8, "axes.grid": False,
    "grid.color": LINE, "grid.linewidth": 0.8, "xtick.major.size": 0, "ytick.major.size": 0, "axes.spines.top": False, "axes.spines.right": False,
    "lines.solid_capstyle": "round", "axes.unicode_minus": True})


def title(ax, head, sub, y=1.0, x=0.0, dy=0.062):
    ax.text(x, y + dy, head, transform=ax.transAxes, fontsize=16, fontweight="semibold", color=TEXT, va="bottom")
    ax.text(x, y + 0.018, sub, transform=ax.transAxes, fontsize=11.5, color=DIM, va="bottom")


def stat(fig, x, y, value, label, color=TEXT):
    fig.text(x, y, value, fontsize=27, fontweight="semibold", color=color, va="bottom")
    fig.text(x, y - 0.008, label, fontsize=11.5, color=DIM, va="top", linespacing=1.4)
