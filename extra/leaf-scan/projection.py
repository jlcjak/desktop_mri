"""Scientific figures for fixed projections. No smoothing, target mask or overlay."""

from simulate import D, read, linear, C, json
from figures import new, text, canvas, rule, COLOR, INK, TEAL, LIGHT, WHITE, plt


def signed(name):
    p, a, k, j = read(name)
    return linear(k, p, C, 321, round(321 * p.fovz / p.fov) | 1).real[:, 0, :].T, p


def render(whole):
    if whole:
        title = "The whole leaf, viewed face-on"
        subtitle = "The same 20 mm model in a wider field. Each view sums the signal through the full thickness."
        names = ["face", "face-deep", "face-deep-muted"]
        labels = ["1 h 37 min", "15 h 30 min", "15 h 30 min"]
        desc = ["Film contrast", "Film contrast", "Reduced vein contrast"]
        foot = "The brightest branches start to separate with longer averaging. They fade if the tissue contrast is weaker."
        bottom = "Experimental 2D plans  /  16.8 × 24 mm field  /  one simulated magnet set  /  no physical scan"
        base = "whole"
        dx = 2
    else:
        title = "Would the central rib show up?"
        subtitle = "The existing plant preset, simulated on an 8 × 8 mm section. The outer shape stays the same in all three tests."
        names = ["section", "section-muted", "section-null"]
        labels = ["Film contrast", "Reduced contrast", "No vein contrast"]
        desc = ["Strong assigned vein signal", "¼ of assigned differences", "No added vein signal"]
        foot = "Central rib detected in the full scan and both halves"
        bottom = "100 min projection  /  10.4 × 10.4 mm field  /  256 noise trials on one model  /  no physical scan"
        base = "section"
        dx = 1
    imgs = [signed(name) for name in names]
    limit = max(a.max() for a, p in imgs)
    width = 370
    height = width * imgs[0][1].fov / imgs[0][1].fovz
    y = 254
    line = y + height + 29
    fig = new(1240, line + (143 if whole else 187))
    text(fig, 45, 24, "DESKTOP MRI     /     36 mT", 11, TEAL, 700)
    text(fig, 1195, 24, "SIMULATION", 11, TEAL, 700, "right")
    text(fig, 44, 55, title, 29, INK, 700)
    text(fig, 46, 116, subtitle, 13, LIGHT)
    rule(fig, 46, 163, 1148)
    d = json.loads((D / "scores.json").read_text())["results"]
    if not whole:
        text(fig, 46, line + 18, foot, 13, INK, 700)
    for i, ((a, p), t, b, n) in enumerate(zip(imgs, labels, desc, names)):
        x = 45 + i * 390
        text(fig, x, 186, t, 18, INK, 700)
        text(fig, x, 222, b, 11, LIGHT, 500)
        ax = canvas(fig, x, y, width, height)
        w, h = p.fovz / 2, p.fov / 2
        ax.imshow(
            a,
            cmap=COLOR,
            vmin=0,
            vmax=limit,
            extent=(-w, w, -h, h),
            origin="lower",
            interpolation="bilinear",
        )
        ax.axis("off")
        right = w * 0.87
        ax.plot([right - dx, right], [-h * 0.86] * 2, c=WHITE, lw=2, solid_capstyle="butt")
        ax.text(
            right - dx / 2, -h * 0.79, f"{dx} mm", color=WHITE, size=9, ha="center", va="bottom"
        )
        if not whole:
            text(fig, x, line + 57, str(d[n]["split"]["mid"]) + " / 256", 19, TEAL, 700)
    rule(fig, 46, line, 1148)
    if whole:
        text(fig, 46, line + 18, foot, 13, INK, 700)
    text(fig, 46, line + (65 if whole else 112), bottom, 11, LIGHT)
    text(
        fig,
        46,
        line + (95 if whole else 142),
        "One brightness scale across all panels. The images use the same noise seed and no sharpening.",
        10,
        LIGHT,
    )
    fig.savefig(D / (base + ".png"), dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    render(False)
    render(True)
