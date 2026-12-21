"""Plots of calculated signals only. No photo editing or generated specimen images."""

from pathlib import Path
import numpy as np
import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle as Circle
from matplotlib.colors import LinearSegmentedColormap
from mm_study import OUT
from encoding import Plan, Cal, linear

HERE = Path(__file__).parent
MEDIA = HERE.parent / "media"
MEDIA.mkdir(exist_ok=True)
PAPER = "#F5F5F1"
INK = "#142528"
LIGHT = "#546566"
LINE = "#BCCAC6"
TEAL = "#007969"
COPPER = "#A14619"
MUTE = "#EBEDE6"
WHITE = "#FCFCF7"
NIGHT = "#071214"
COLOR = LinearSegmentedColormap.from_list(
    "signal", ["#050a0d", "#233035", "#566669", "#889997", "#bccac5", "#ededde", "#fffdf6"], 512
)
FONT = (
    "Noto Sans" if Path("/usr/share/fonts/noto/NotoSans-Regular.ttf").is_file() else "DejaVu Sans"
)
plt.rcParams.update(
    {"font.family": FONT, "font.size": 10, "pdf.fonttype": 42, "axes.unicode_minus": False}
)


def new(w, h):
    return plt.figure(figsize=(w / 100, h / 100), facecolor=PAPER, dpi=130)


def text(f, x, y, s, size=11, color=INK, weight=400, align="left", **kw):
    w, h = f.get_size_inches() * 100
    return f.text(
        x / w, 1 - y / h, s, ha=align, va="top", fontsize=size, color=color, weight=weight, **kw
    )


def rule(f, x, y, w, height=1, color=LINE):
    W, H = f.get_size_inches() * 100
    f.add_artist(
        Rectangle(
            (x / W, 1 - (y + height) / H),
            w / W,
            height / H,
            transform=f.transFigure,
            lw=0,
            fc=color,
        )
    )


def canvas(f, x, y, w, h):
    W, H = f.get_size_inches() * 100
    return f.add_axes((x / W, 1 - (y + h) / H, w / W, h / H))


def load(key):
    d = np.load(OUT / (key + ".npz"), allow_pickle=False)
    m = json.loads(str(d["metadata"]))
    return d, m, Plan(**m["plan"]), Cal(**m["cal"])


def section(f, x, y, d, p, c, k, side=False, rotate=False, factor=None):
    v = linear(k, p, c, n=201, nz=201 if p.angles == 1 else 1)
    a = v[:, 0].real if side else v[0].real
    if rotate:
        a = a.T
    ax = canvas(f, x, y, d, d)
    scale = p.fov
    bound = scale / 2
    ax.imshow(
        a,
        cmap=COLOR,
        vmin=0,
        vmax=factor or a.max(),
        interpolation="bilinear",
        origin="lower",
        extent=(-bound, bound, -bound, bound),
    )
    ax.set_axis_off()
    ax.plot(
        [0.62 * bound, 0.62 * bound + 1],
        [-0.79 * bound] * 2,
        lw=2.3,
        color=WHITE,
        solid_capstyle="butt",
    )
    ax.text(
        0.62 * bound + 0.5, -0.69 * bound, "1 mm", ha="center", va="bottom", fontsize=8, color=WHITE
    )
    return a.max()


def trace(f, x, y, d, data, full=False, vertical=0.0):
    mdata = json.loads(str(data["metadata"]))
    p = Plan(**mdata["plan"])
    c = Cal(**mdata["cal"])
    t = np.linspace(-p.fov / 2, p.fov / 2, 261)
    from profiles import evaluate

    xyz = np.outer(t, np.array(mdata["example"]["test_line_xyz"])) + np.array(
        mdata["example"]["point_xyz_mm"]
    )
    k = (evaluate(xyz, p, c) @ data["kspace"].ravel()).real
    m = k.max()
    ax = canvas(f, x, y, d, 114)
    ax.set_facecolor(PAPER)
    for u in (-2.0, 0.0, 2.0):
        ax.axvspan(u - 0.5, u + 0.5, color="#DCE7E1", zorder=-3, ec="none")
    ax.axhline(0, color="#879894", lw=0.8, zorder=-2)
    ax.plot(t, k / m, color=TEAL, lw=1.8, zorder=2)
    ax.set_xlim(-p.fov / 2, p.fov / 2)
    ax.set_ylim(-0.5, 1.08)
    ax.set_xticks([-4, -2, 0, 2, 4], ["−4", "−2", "0", "2", "4 mm"])
    ax.tick_params(left=False, labelleft=False, bottom=False, labelcolor=LIGHT, labelsize=9, pad=1)
    for s in ax.spines.values():
        s.set_visible(False)


def save(f, name):
    f.savefig(MEDIA / (name + ".png"), dpi=160, facecolor=f.get_facecolor())
    f.savefig(
        MEDIA / (name + ".pdf"),
        dpi=180,
        facecolor=f.get_facecolor(),
        metadata={"CreationDate": None, "ModDate": None},
    )
    plt.close(f)


def evidence():
    f = new(1410, 978)
    text(
        f,
        54,
        34,
        "DESKTOP MRI     /     36 mT                                      SIMULATED DATA",
        11,
        TEAL,
        700,
    )
    text(f, 54, 69, "Can we see a 1 mm feature?", 29, INK, 700)
    text(
        f,
        55,
        135,
        "Three oil columns run through the sample. Each is 1 mm across, with 1 mm of solid wall between them.",
        13,
        LIGHT,
    )
    rule(f, 54, 185, 1302)
    keys = ["end-x", "volume-x", "deep-x"]
    times = ["1 h 47 min", "7 h 59 min", "15 h 50 min"]
    for i, (key, t) in enumerate(zip(keys, times)):
        x = 54 + 444 * i
        d, m, p, c = load(key)
        text(f, x, 207, "End projection" if i == 0 else "Centre slice", 16, INK, 700)
        text(f, x + 414, 211, t, 13, LIGHT, 500, "right")
        section(f, x, 254, 414, p, c, d["kspace"])
        trace(f, x, 692, 414, d)
        score = m["example"]["score"]
        a = score["pass_line"]
        text(f, x, 852, "Pass" if a else "Below threshold", 13, TEAL if a else COPPER, 700)
        text(
            f,
            x + 414,
            852,
            "Weakest dip   %.1f σ" % score["min_dip_over_noise"],
            12,
            LIGHT,
            500,
            "right",
        )
    rule(f, 54, 895, 1302)
    text(
        f,
        54,
        910,
        "The projection adds signal through 8 mm. Both slices use a single depth. Green bands mark the known bores.",
        11,
        INK,
    )
    text(
        f,
        54,
        937,
        "Each plot has its own vertical scale. The signed profiles retain negative noise. Predicted scan times exclude USB overhead.",
        10,
        LIGHT,
    )
    save(f, "channels")


def fixed():
    f = new(1410, 978)
    text(
        f,
        54,
        34,
        "DESKTOP MRI     /     FIXED VIEW                                      SIMULATED DATA",
        11,
        TEAL,
        700,
    )
    text(f, 54, 69, "The stationary test and its control", 29, INK, 700)
    text(
        f,
        55,
        135,
        "The tubes point into the picture. The right-hand sample has an empty middle tube. No motor motion is required.",
        13,
        LIGHT,
    )
    rule(f, 54, 185, 1302)
    keys = ["scout-z", "detail-z", "detail-fixed_gap"]
    titles = ["Quick look", "Full projection", "Missing middle"]
    prev = None
    for i, (key, n) in enumerate(zip(keys, titles)):
        x = 54 + 444 * i
        d, m, p, c = load(key)
        text(f, x, 207, n, 16, INK, 700)
        text(f, x + 414, 211, "%d min" % round(p.seconds / 60), 13, LIGHT, 500, "right")
        scale = section(f, x, 254, 414, p, c, d["kspace"], True, True, prev if i == 2 else None)
        prev = scale
        trace(f, x, 692, 414, d)
        a = m["noise"]["1.0"]
        text(
            f,
            x,
            852,
            ("%d / %d " % (a["separated"], a["trials"]))
            + ("false positives" if i == 2 else "passes"),
            13,
            TEAL if i < 2 else COPPER,
            700,
        )
    rule(f, 54, 895, 1302)
    text(
        f,
        54,
        910,
        "The plots show the three channels from left to right. Green bands mark the three test positions.",
        11,
        INK,
    )
    text(
        f,
        54,
        937,
        "Images integrate through the sample. Counts vary read noise on one model. Repeat independently before drawing conclusions.",
        10,
        LIGHT,
    )
    save(f, "stationary")


if __name__ == "__main__":
    evidence()
    fixed()
