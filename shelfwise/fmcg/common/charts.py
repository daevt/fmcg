"""One visual style for every figure in the notebooks, the report and the slides.

Style and palette follow the design guide of figures4papers by Chen Liu
(https://github.com/ChenLiu-1996/figures4papers, CC BY-NC 4.0): few strong lines, no grid,
soft colours, one dark blue for the proposed method. Unlike the guide, bars always start at zero.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .settings import FIGURES  # noqa: E402

# Every colour has one meaning in all figures.
OURS = "#0F4D92"                                        # proposed method, key result
ALERT = "#B64342"                                       # limits, problems
GREEN, SALMON, SAND, TEAL = "#8BCF8B", "#E9A6A1", "#F2D58B", "#42949E"
NEUTRAL, GREY, INK = "#CFCECE", "#767676", "#272727"    # context, support, text

CATEGORY_COLORS = {"fresh": GREEN, "packaged": "#D9A67E"}
MODEL_COLORS = {"LightGBM": OURS, "Linear regression": GREEN, "SARIMAX": SAND, "Seasonal naive": "#C9B3D9",
                "Moving average": SALMON, "Holt-Winters": NEUTRAL}
COST_COLORS = {"shortage_cost": SALMON, "waste_cost": SAND, "holding_cost": NEUTRAL}
EDGE = {"edgecolor": INK, "linewidth": 1.1}             # keeps bars apart in black and white print

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"], "font.size": 13,
    "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 1.8, "axes.edgecolor": INK,
    "axes.labelcolor": INK, "axes.titlesize": 14, "axes.titleweight": "bold", "axes.unicode_minus": True,
    "xtick.major.width": 1.8, "ytick.major.width": 1.8, "xtick.major.size": 5, "ytick.major.size": 5,
    "xtick.color": INK, "ytick.color": INK, "text.color": INK, "lines.linewidth": 2.2,
    "legend.frameon": False, "legend.fontsize": 12, "savefig.dpi": 300, "savefig.bbox": "tight",
})


def legend_above(target, columns, y=1.0):
    """Put the legend above the data, so it never covers a value."""
    target.legend(ncols=columns, loc="lower center", bbox_to_anchor=(0.5, y), columnspacing=1.4, handlelength=1.4)


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png")
    plt.close(fig)
