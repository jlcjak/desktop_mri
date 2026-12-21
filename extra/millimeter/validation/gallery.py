"""Diagnostic figures. All raster fields come directly from saved Fourier samples."""

from figures import (
    COLOR,
    COPPER,
    Circle,
    INK,
    LIGHT,
    OUT,
    Rectangle,
    TEAL,
    WHITE,
    canvas,
    json,
    load,
    new,
    np,
    rule,
    save,
    text,
)
from mm_study import assemble, linear


def label(f, x, y, num, title, sub):
    text(f, x, y, num, 10, TEAL, 700)
    text(f, x + 36, y - 6, title, 16, INK, 700)
    text(f, x, y + 34, sub, 11, LIGHT)


def display(f, x, y, size, arr, field, peak, centres=False):
    ax = canvas(f, x, y, size, size)
    lim = field / 2
    ax.imshow(
        arr,
        cmap=COLOR,
        vmin=0,
        vmax=peak,
        origin="lower",
        extent=(-lim, lim, -lim, lim),
        interpolation="bilinear",
    )
    ax.set_axis_off()
    w = 0.68 * lim
    ax.plot([w - 0.5, w + 0.5], [-0.81 * lim] * 2, color=WHITE, lw=2.5, solid_capstyle="butt")
    ax.text(w, -0.75 * lim, "1 mm", ha="center", va="bottom", fontsize=8, color=WHITE)
    if centres:
        for xx in (-3, -1, 1, 3):
            for zz in (-3, -1, 1, 3):
                ax.add_patch(
                    Circle((xx, zz), 0.77, ec="#86d8cf", fill=False, lw=0.8, ls=(1, (2, 4)))
                )


def phantom(f, x, y, size, cells, field):
    s = canvas(f, x, y, size, size)
    lim = field / 2
    s.set_xlim(-lim, lim)
    s.set_ylim(-lim, lim)
    s.set_aspect("equal")
    s.set_axis_off()
    s.add_patch(Rectangle((-lim, -lim), field, field, lw=0, fc="#e3e8e3"))
    for i, zz in enumerate((3, 1, -1, -3)):
        for j, xx in enumerate((-3, -1, 1, 3)):
            filled = cells[i][j]
            s.add_patch(Circle((xx, zz), 0.997, ec="#849491", fc=WHITE, lw=1))
            s.add_patch(
                Circle(
                    (xx, zz),
                    0.5,
                    ec="#9b5b16" if filled else "#b6c1ba",
                    fc="#d88937" if filled else "#e3e8e3",
                    lw=1,
                )
            )
    s.plot([3.1, 4.1], [-4.48] * 2, color=INK, lw=2.3, solid_capstyle="butt")
    s.text(2.84, -4.47, "1 mm", ha="right", va="center", fontsize=8, color=INK)
    s.text(-4, -4.47, "Oil in amber", ha="left", va="center", fontsize=8, color=INK)


def pattern():
    src = json.loads((OUT / "patterns.json").read_text())["data"]
    truth = src["detail-nominal"]["example"]["truth"]
    f = new(1410, 855)
    text(
        f,
        54,
        30,
        "DESKTOP MRI     /     36 mT                                          SIMULATION",
        11,
        TEAL,
        700,
    )
    text(f, 54, 65, "Read a hidden pattern in 1 mm channels", 29, INK, 700)
    text(
        f,
        55,
        126,
        "The scanner stays still. Its two gradient axes encode one view through 8 mm of liquid.",
        14,
        LIGHT,
    )
    rule(f, 54, 178, 1302)
    x = 54
    label(f, x, 215, "01", "Inside the pack", "1 mm bores on 2 mm centres")
    phantom(f, x, 290, 414, truth, 10.4)
    for i, name in enumerate(("scout", "detail")):
        d = np.load(OUT / f"pattern-{name}.npz")
        x = 498 + 444 * i
        label(
            f,
            x,
            215,
            f"0{i + 2}",
            ("15 min preview", "75 min detail")[i],
            "10.4 mm field, no motor movement",
        )
        display(f, x, 290, 414, d["signed"], 10.4, 0.087)
    scans = [
        src[n + "-nominal"]["1.0"]["split_consensus"]["entire_correct"] for n in ("scout", "detail")
    ]
    text(f, 54, 725, "Separate test with 512 random patterns", 12, INK, 700)
    for i, k in enumerate(scans):
        text(
            f,
            498 + 444 * i,
            725,
            f"{k} of 512 read correctly in full",
            12,
            TEAL if i else COPPER,
            700,
        )
    rule(f, 54, 778, 1302)
    text(
        f,
        54,
        794,
        "One modeled magnet set, nominal noise and known grid positions. The decoder saw no answer key. A repeat on real hardware is essential.",
        11,
        LIGHT,
    )
    save(f, "hidden-pattern")


def comparison():
    f = new(1410, 931)
    text(
        f,
        54,
        31,
        "DESKTOP MRI     /     36 mT                                          SIMULATION",
        11,
        TEAL,
        700,
    )
    text(f, 54, 68, "The same test object, two scan designs", 29, INK, 700)
    text(
        f,
        55,
        130,
        "Each channel is 1 mm wide. The three centres are spaced 2 mm apart. The frame, coil and boards stay the same.",
        13,
        LIGHT,
    )
    rule(f, 54, 184, 1302)
    d = np.load(OUT / "v1-overnight.npz")
    q = d["clean"]
    crop = q[48:153, 48:153]
    raw, m, p, c = load("volume-x")
    k = assemble(raw["signals_mV"].astype("D"), p, c)
    clear = linear(k, p, c, 201, 1)[0].real
    raw2, m2, p2, c2 = load("detail-z")
    final = linear(raw2["kspace"], p2, c2, 201, 201)[:, 0, :].real.T
    for i, (name, subtitle, data, field, measure, conclusion) in enumerate(
        [
            (
                "Archived volume",
                "7 h 48 min   /   central slice",
                crop,
                len(crop) * 20 / 201,
                "2.51 mm point width",
                "Even without read noise, adjacent peaks merge.",
            ),
            (
                "New volume",
                "7 h 59 min   /   central slice",
                clear,
                10.4,
                "0.94 mm point width",
                "With read noise, some runs miss a gap.",
            ),
            (
                "New fixed projection",
                "75 min   /   through the sample",
                final,
                10.4,
                "0.97 mm point width",
                "A stronger signal with depth integrated.",
            ),
        ]
    ):
        x = 54 + 444 * i
        label(f, x, 218, f"0{i + 1}", name, subtitle)
        display(f, x, 292, 414, data, field, float(data.max()))
        text(f, x, 723, measure, 14, TEAL, 700)
        text(f, x, 767, conclusion, 11, INK)
    rule(f, 54, 824, 1302)
    text(
        f,
        54,
        843,
        "The two volume views omit read noise to isolate the change in spatial blur. The projection includes it and uses a reoriented sample.",
        11,
        INK,
    )
    text(
        f,
        54,
        874,
        "Widths are ideal central full widths at half maximum. Each view is scaled to its own peak. A physical measurement is still needed.",
        11,
        LIGHT,
    )
    save(f, "comparison")


if __name__ == "__main__":
    pattern()
    comparison()
