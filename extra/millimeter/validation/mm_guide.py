"""A4 report and printable registration sheet for the mm-2 demonstrator."""

import os
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

MM = Path(__file__).resolve().parents[1]
MEDIA = MM / "media"
OUT = MM / "output"
OLD = MM.parent / "media"
INK = "#142528"
GRAY = "#465D5D"
PAPER = "#F5F5F1"
WHITE = "#FFFFFF"
TEAL = "#006C60"
SEAM = "#B9C9C4"
WASH = "#E7F1EC"
RUST = "#984214"
ORANGE = "#DA8834"
TINT = "#F8EDE2"
BP = mm
font = Path(os.environ.get("MRI_GUIDE_FONT_DIR", "/usr/share/fonts/noto"))
for label, name in [("R", "Regular"), ("B", "Bold"), ("M", "Medium")]:
    pdfmetrics.registerFont(TTFont(label, str(font / f"NotoSans-{name}.ttf")))


def page(x):
    return A4[1] - x * mm


def text(x, y, s, size=10, weight="R", color=INK, align="left", maxw=None):
    if s is None:
        return
    q = stringWidth(s, weight, size) / mm
    if maxw is not None:
        assert q <= maxw + 0.05, (s, q, maxw)
    x = x - (q if align == "right" else q / 2 if align == "middle" else 0)
    assert x > 1 and x + q <= 209 and 1 <= y <= 295, (x, y, s, q)
    c.setFont(weight, size)
    c.setFillColor(HexColor(color))
    c.drawString(x * mm, page(y), s)


def rect(x, y, w, h, fill=None, stroke=None, line=0.24):
    if fill:
        c.setFillColor(HexColor(fill))
    if stroke:
        c.setStrokeColor(HexColor(stroke))
    c.setLineWidth(line * mm)
    c.rect(x * mm, page(y + h), w * mm, h * mm, fill=int(bool(fill)), stroke=int(bool(stroke)))


def disk(x, y, r, fill=None, stroke=GRAY, line=0.24):
    if fill:
        c.setFillColor(HexColor(fill))
    if stroke:
        c.setStrokeColor(HexColor(stroke))
    c.setLineWidth(line * mm)
    c.circle(x * mm, page(y), r * mm, fill=int(bool(fill)), stroke=int(bool(stroke)))


def rule(x, y, u, v=None, color=SEAM, t=0.22):
    if v is None:
        v = y
    c.setLineWidth(t * mm)
    c.setStrokeColor(HexColor(color))
    c.line(x * mm, page(y), u * mm, page(v))


def para(x, y, w, s, size=10.4, lead=5.45, color=GRAY, weight="R", limit=278):
    for line in simpleSplit(s, weight, size, w * mm):
        assert y <= limit, (y, limit, line)
        text(x, y, line, size, weight, color, maxw=w)
        y += lead
    return y


def note(x, y, w, head, body, limit=278, accent=TEAL):
    text(x, y, head, 11.4, "B", accent, maxw=w)
    return para(x, y + 7, w, body, 10.05, 5.25, limit=limit)


def image(path, x, y, w, maxh=174):
    src = ImageReader(str(path))
    W, H = src.getSize()
    h = w * H / W
    assert h <= maxh, (path, h, maxh)
    c.drawImage(src, x * mm, page(y + h), w * mm, h * mm, mask="auto")
    return y + h


def header(i, chapter, title, body=""):
    c.bookmarkPage("page-" + str(i))
    c.addOutlineEntry(title, "page-" + str(i), level=0)
    text(15, 14, "DESKTOP MRI     /     36 mT", 9, "B", TEAL)
    text(195, 14, "MM–2     /     " + chapter.upper(), 9, "B", GRAY, "right")
    rule(15, 19, 195)
    text(15, 34, title, 22, "B", INK, maxw=181)
    if body:
        para(15, 44, 180, body, 10.3, 5.2, limit=56)
    rule(15, 281, 195)
    text(
        15,
        288,
        "DESIGN STUDY     /     INANIMATE SAMPLES ONLY     /     ORDER ON HOLD",
        8.2,
        "B",
        GRAY,
    )
    text(195, 288, f"{i:02}     /     11", 8.5, "B", TEAL, "right")


def box(y, title, words, h=28):
    rect(15, y, 180, h, TINT)
    text(20, y + 7.5, title, 10.8, "B", RUST, maxw=170)
    para(20, y + 14.2, 170, words, 9.65, 4.7, limit=y + h - 2)


def tbl(y, widths, rows, *, line=10, fs=9.6):
    assert sum(widths) == 180
    for i, row in enumerate(rows):
        if not i:
            rect(15, y, 180, line, INK)
        elif i % 2:
            rect(15, y, 180, line, PAPER)
        x = 15
        for j, (w, v) in enumerate(zip(widths, row, strict=True)):
            text(
                x + 3,
                y + line / 2 + 1.25,
                str(v),
                fs,
                "B" if not i or j == 0 else "R",
                WHITE if not i else INK,
                maxw=w - 4,
            )
            x += w
        y += line
    rule(15, y, 195)
    return y


def cover():
    header(1, "Design decision", "A 1 mm target for the desktop MRI")
    text(
        15,
        45,
        "The strongest first demonstration is a stationary scan through three liquid channels.",
        11,
        "M",
        GRAY,
    )
    image(OLD / "machine.png", 15, 53, 180, 103)
    text(
        15,
        160,
        "Saved assembly render. The frame, coil, boards and motor carry over from the archived design.",
        9,
        "R",
        GRAY,
    )
    rule(15, 166, 195)
    note(
        15,
        177,
        84,
        "What changes",
        "New RP2040 firmware measures 24 echoes after one spatial encoding. The computer combines them, checks two interleaved subsets and retains every ADC byte.",
        limit=217,
    )
    note(
        109,
        177,
        86,
        "What the target means",
        "Three 1 mm bores, separated by 1 mm of solid material. The expected image is a row of three clear peaks. Absolute distance accuracy and tiny isolated objects need separate tests.",
        limit=217,
    )
    text(15, 220, "Smallest build change", 11.4, "B", INK)
    para(
        15,
        227,
        180,
        "Keep both PCB designs at two layers. Add a sealed test insert and a measured calibration. Leave the motor unconnected for the first demonstration. No new magnet, digital board or machined frame is required by this design.",
        limit=241,
    )
    box(
        246,
        "Do not order or run unattended",
        "This is a numerical design study. This hardware has no measured echo or image yet. Resolve the supply, assembly, power and RF checks on page 10 before committing to a build.",
        28,
    )
    c.showPage()


def decisions():
    header(
        2,
        "Resolution",
        "Smaller field, more measurements",
        "The new scan spends more time measuring fine detail in the central region. A longer scan with the same encoding mostly improves the contrast against noise.",
    )
    image(MEDIA / "comparison.png", 15, 58, 180, 120)
    tbl(
        184,
        [47, 48, 38, 47],
        [
            ["Mode", "Encoded field, mm", "Ideal width", "Minimum time"],
            ["Archived volume", "20 × 20 × 24", "2.42–2.51 mm", "7 h 48 min"],
            ["Stationary detail", "10.4 × 10.4", "0.97 mm", "1 h 15 min"],
            ["End projection", "10.4 × 10.4", "0.94 mm", "1 h 47 min"],
            ["Thicker slices", "10.4 × 10.4 × 14.4", "0.94 / 1.82 mm", "7 h 35 min"],
            ["Volume", "10.4 × 10.4 × 14.4", "0.94–0.96 mm", "7 h 59 min"],
            ["Long volume", "10.4 × 10.4 × 14.4", "0.94–0.96 mm", "15 h 50 min"],
        ],
        line=8.1,
        fs=9,
    )
    para(
        15,
        249,
        180,
        "The quoted width is the central point response at half its peak, before field and noise errors. The fine volume samples a nominal 0.612 × 0.612 × 0.686 mm grid. A much finer display grid adds no detail. Times are rounded estimates and exclude setup, motion and USB delays.",
        10,
        5.25,
        limit=272,
    )
    c.showPage()


def puzzle():
    header(
        3,
        "A reveal for the demo",
        "Hide a pattern inside the sample",
        "Begin with three channels. Once that test repeats, have another person fill a pattern, hide it in an opaque nonmetallic envelope and keep the answer separate until you save the result.",
    )
    image(MEDIA / "hidden-pattern.png", 15, 58, 180, 110)
    note(
        15,
        180,
        84,
        "Simplest positive test",
        "Place three sealed, touching tubes in a row. Each tube has a 1 mm inside diameter, a 2 mm outside diameter and 8 mm of liquid. The liquid volume is only 6.28 µL per tube. Repeat with the middle tube dry.",
        limit=221,
    )
    note(
        109,
        180,
        86,
        "The 4 × 4 upgrade",
        "Use the same bore and pitch. The decoder knows the grid and requires at least three bright sites. The contents are unknown. An uncertain cell is marked with a question mark. Every cell must agree in both subsets.",
        limit=221,
    )
    rule(15, 226, 195)
    text(15, 236, "What makes the difference", 11.4, "B", INK)
    para(
        15,
        243,
        180,
        "With a 3° twist, a small translation and 2.03 mm pitch, 408 of 512 full patterns passed. Supplying an independently surveyed, slightly imperfect alignment recovered 512. Twice the nominal read noise cut the aligned nominal result to 273. These figures describe a single simulated assembly.",
        10.25,
        5.35,
        limit=272,
    )
    c.showPage()


def diagram():
    header(
        4,
        "Sample preparation",
        "Orient the liquid columns",
        "X follows the main field, Y points up and Z runs along the bore toward the cap. The T winding mostly encodes Y at the first view. A encodes Z. Centre the specimen 56 mm from the rear of the caddy.",
    )
    for j in range(2):
        x = 15 + 92 * j
        rect(x, 60, 88, 84, PAPER)
        text(
            x + 5,
            69,
            ["Fixed view  /  motor disconnected", "Volume  /  between motor stops"][j],
            9,
            "B",
            INK,
            maxw=79,
        )
        for u in (-1, 0, 1):
            X = x + 44 + (u * 8 if j else 0)
            Y = 100 + (u * 8 if not j else 0)
            w, h = (8, 48) if j else (48, 8)
            rect(X - w / 2, Y - h / 2, w, h, WHITE, GRAY, 0.26)
            rect(
                X - w / 3 if not j else X - 2,
                Y - h / 3 if j else Y - 2,
                4 if j else 32,
                32 if j else 4,
                ORANGE,
            )
        rule(x + 7, 121, x + 23, color=TEAL, t=0.4)
        rule(x + 7, 121, x + 7, 104, TEAL, 0.4)
        text(x + 25, 122, "+X", 8, "B", TEAL)
        text(x + 4, 101, "+Z", 8, "B", TEAL)
        text(
            x + 44,
            137,
            ["Tubes along X, row along Z", "Tubes along Z, row along X"][j],
            9,
            "M",
            GRAY,
            "middle",
        )
    text(
        15,
        151,
        "Top view, enlarged. Amber is liquid. Both views use 1 mm bores on 2 mm centres.",
        9,
        "R",
        GRAY,
    )
    tbl(
        157,
        [42, 60, 48, 30],
        [
            ["Finished pack", "X × Y × Z limit, mm", "Across bore¹", "Room²"],
            ["Three tubes", "13.2 × 6.2 × 13.2", "14.58 mm", "0.61 mm"],
            ["Pattern or rods", "11.8 × 9 × 9", "14.84 mm", "0.48 mm"],
            ["Calibration", "11.8 × 8.4 × 8.4", "14.48 mm", "0.66 mm"],
            ["Stepped tubes", "7.5 × 4 × 16.8", "8.50 mm", "3.65 mm"],
        ],
        line=9.2,
        fs=9,
    )
    para(
        15,
        211,
        180,
        "¹ Diagonal of the finished transverse envelope, including seals and secondary containment.   ² Radial margin inside a nominal 15.8 mm round bore. The as-printed bore can be smaller or oval.",
        9,
        4.65,
        limit=225,
    )
    box(
        230,
        "Use fully sealed nonmetallic test pieces only",
        "Check the bore and the closure with actual gauges. Use dry, secure, nonconductive restraint and a second leak barrier. Keep the pack away from the pin and cap. Never rely on friction alone to retain the caddy. Remove both power sources and verify discharge before loading.",
        37,
    )
    c.showPage()


def alignment(standalone=False):
    if standalone:
        text(15, 14, "DESKTOP MRI     /     36 mT", 9, "B", TEAL)
        text(195, 14, "SIMULATED DESIGN     /     TEST OBJECTS ONLY", 9, "B", GRAY, "right")
        rule(15, 19, 195)
        text(15, 34, "Registration sheet at actual size", 22, "B", INK)
        para(
            15,
            44,
            180,
            "Print on A4 at 100%. Disable page fitting. Check both scale bars against a suitable ruler. The sheet is for alignment outside the device. Keep paper, metal rulers and tools out of the magnet area.",
            10.3,
            5.2,
        )
        rule(15, 281, 195)
        text(15, 288, "DESIGN STUDY     /     DIMENSIONAL REFERENCE ONLY", 8.2, "B", GRAY)
    else:
        header(
            5,
            "Print at 100%",
            "Registration sheet at actual size",
            "Print on A4 at 100%. Disable page fitting. Check both scale bars against a suitable ruler. The sheet is for alignment outside the device. Keep paper, metal rulers and tools out of the magnet area.",
        )
    rule(22, 65, 122, color=INK, t=0.23)
    for i in range(11):
        rule(22 + 10 * i, 62, 22 + 10 * i, 68, INK, 0.18)
    text(22, 74, "100 mm horizontal", 9, "B")
    rule(181, 65, 181, 115, INK, 0.23)
    for i in range(6):
        rule(178, 65 + 10 * i, 184, 65 + 10 * i, INK, 0.18)
    text(188, 121, "50 mm vertical", 8.8, "B", INK, "right")
    text(15, 86, "Caddy datum", 10.6, "B", TEAL)
    rect(22, 93, 120.4, 15.8, None, GRAY, 0.14)
    rule(78, 89, 78, 112, TEAL, 0.25)
    rect(78 - 6.6, 100.9 - 3.1, 13.2, 6.2, None, TEAL, 0.14)
    text(22, 116, "Rear", 8.5, "M")
    text(78, 116, "56 mm to centre", 8.5, "B", TEAL, "middle")
    text(142.4, 116, "Cap end", 8.5, "M", INK, "right")
    text(15, 132, "Liquid layout, looking along each set of tubes", 10.6, "B", TEAL)
    for x, label in [(33, "Triplet"), (77, "4 × 4 pack"), (124, "Dark rods"), (168, "Bore check")]:
        y = 150
        rule(x - 10, y, x + 10, color=SEAM, t=0.10)
        rule(x, y - 10, x, y + 10, SEAM, 0.10)
        if x == 168:
            disk(x, y, 7.9, None, INK, 0.13)
            rect(x - 5.9, y - 4.5, 11.8, 9.0, None, TEAL, 0.12)
        elif x == 124:
            disk(x, y, 3.8, None, INK, 0.12)
            for u in (-2, 0, 2):
                disk(x + u, y, 0.5, None, INK, 0.1)
        elif x == 33:
            for u in (-2, 0, 2):
                disk(x + u, y, 1.0, None, INK, 0.1)
                disk(x + u, y, 0.5, None, TEAL, 0.1)
        else:
            for u in (-3, -1, 1, 3):
                for v in (-3, -1, 1, 3):
                    disk(x + u, y + v, 1.0, None, INK, 0.1)
                    disk(x + u, y + v, 0.5, None, TEAL, 0.1)
        text(x, 166, label, 9, "M", INK, "middle")
    rule(15, 173, 195)
    text(15, 183, "Six positions for the separate 2 mm calibration channel", 10.6, "B", TEAL)
    for i, (t, z) in enumerate(((0, 0), (-2.2, 0), (2.2, 0), (0, -2.2), (0, 2.2), (1.6, -1.6))):
        x = 27 + 31 * i
        y = 201
        disk(x, y, 7.9, None, GRAY, 0.12)
        rule(x - 9, y, x + 9, color=SEAM, t=0.1)
        rule(x, y - 9, x, y + 9, SEAM, 0.1)
        disk(x + t, y - z, 1.0, None, TEAL, 0.16)
        text(x, 216, ("Check" if i == 5 else f"Fit {i + 1}"), 8.9, "B", INK, "middle")
        text(x, 222, f"({t:g}, {z:g})".replace("-", "−"), 8.8, "R", GRAY, "middle")
    para(
        15,
        234,
        180,
        "View along X with +Y to the right and +Z up. Position pairs are (Y, Z) in mm. Fit the first five and reserve the last for a blind check. Record the actual positions measured independently. The nominal printed marks are insufficient for calibration.",
        9.8,
        5.25,
        limit=253,
    )
    para(
        15,
        262,
        180,
        "Verify the true inside diameter, centre spacing and minimum solid gap optically before claiming a feature size. Include measurement uncertainty. Dry-fit a dummy before inserting a sealed pack.",
        9.8,
        5.25,
        limit=275,
    )
    c.showPage()


def acquisition():
    header(
        6,
        "Electronics and timing",
        "What each measurement records",
        "The RF coil excites all the liquid. Two stationary windings give different positions different phases. The same RF coil receives the sum. A computer combines many such measurements into an image.",
    )
    # Diagram uses the actual windows of a detail shot. The vertical scale indicates gates only.
    rect(15, 57, 180, 69, PAPER)
    text(20, 66, "STATIONARY DETAIL     /     ONE SHOT", 8.7, "B", TEAL)
    tx = lambda us: 48 + us / 40000 * 139
    for i, desc in enumerate(("RF", "T winding", "A winding", "ADC")):
        y = 77 + i * 10
        text(20, y + 1, desc, 8.4, "M")
        rule(48, y, 187, color=SEAM, t=0.18)
    for i in range(24):
        t = 256 + 6600 + 1400 * i
        m = 3556 if not i else t - 700
        rect(tx(m - 41), 71, max(0.35, tx(82) - 48), 6, INK)
        rect(tx(t - 140), 101, tx(280) - 48, 6, TEAL)
    rect(tx(235.5), 73, 0.32, 4, INK)
    rect(tx(466), 82, tx(2260) - 48, 5, ORANGE)
    rect(tx(3766), 92, tx(1760) - 48, 5, ORANGE)
    for i in range(5):
        text(tx(i * 10000), 117, f"{10 * i}" + (" ms" if i == 4 else ""), 8.2, "R", GRAY, "middle")
    para(
        15,
        134,
        180,
        "Timing in milliseconds. One illustrative T pulse precedes refocusing, and one A pulse follows it. The precise gate widths depend on the encoding. RF lines are widened for print.",
        9.3,
        4.7,
        limit=142,
    )
    note(
        15,
        155,
        84,
        "01   Encode once",
        "The first echo arrives 6.6 ms after excitation in detail mode. The same spatial measurement is repeated at 24 echo centres, 1.4 ms apart. This adds signal averaging without requiring another coil.",
        limit=196,
    )
    note(
        109,
        155,
        86,
        "02   Keep the phase",
        "Alternate the initial pulse by 180°. Combine opposite shots in pairs. A repeating eight-pulse phase cycle and a reference estimate let the receiver combine echoes without cancelling the encoded phase.",
        limit=196,
    )
    note(
        15,
        206,
        84,
        "03   Record the voltage",
        "The ADC samples at 22 million conversions per second. Each 280 µs window keeps 6,160 eight-bit samples. A 240 µs fit estimates the RF amplitude and phase. A whole train carries 147,840 bytes.",
        limit=247,
    )
    note(
        109,
        206,
        86,
        "04   Check the reconstruction",
        "Two zero-gradient references bracket every view. The host checks timing, clipping, drift, byte counts and CRCs. It saves the full signed image and repeats the analysis on alternating pairs.",
        limit=247,
    )
    rule(15, 251, 195)
    para(
        15,
        260,
        180,
        "The firmware times the pulses. USB carries commands and raw results between shots. The computer needs about 2.21 GB for the 75-minute scan and 28.1 GB for the long volume, plus free space for replay and exports.",
        9.6,
        5.1,
        limit=276,
    )
    c.showPage()


def reliability():
    header(
        7,
        "3D evidence",
        "The overnight limit",
        "The end projection collects signal through the full length. A 3D slice gives up that advantage. In the 8-hour example, the middle peak is visible but one gap fails the contrast test.",
    )
    image(MEDIA / "channels.png", 15, 58, 180, 126)
    text(15, 192, "A tougher repeat test", 11.4, "B", TEAL)
    tbl(
        198,
        [57, 44, 36, 43],
        [
            ["Mode", "Whole scan", "Both halves¹", "Middle dry²"],
            ["Stationary detail", "256 / 256", "256 / 256", "0 / 256"],
            ["End projection", "256 / 256", "256 / 256", "0 / 256"],
            ["Volume, X row", "248 / 256", "57 / 256", "0 / 256"],
            ["Long volume, X row", "256 / 256", "214 / 256", "0 / 256"],
        ],
        line=8.5,
        fs=9.15,
    )
    para(
        15,
        249,
        180,
        "¹ Require the whole scan and both interleaved halves to pass on a preselected line.   ² False positives using that same rule. This is a separate noise experiment from the images above. The same simulated magnet set is reused. Real placement, heating and interference can affect every repeat.",
        9.9,
        5.2,
        limit=273,
    )
    c.showPage()


def thicker():
    header(
        8,
        "3D demonstration",
        "A useful trade for the first volume",
        "Keep the fine detail across the bore. Use 11 encodings along Z and spend the saved time averaging. This yields 0.94 mm ideal in-plane width and 1.82 mm along Z in 7 h 35 min.",
    )
    image(MEDIA / "slices.png", 15, 57, 180, 102)
    para(
        15,
        163,
        180,
        "The middle tube sits 3 mm closer to the cap. The green line marks the cross-section shown at right. Open the interactive viewer, experiment 09, to move the line through the sample.",
        9.35,
        4.7,
        limit=174,
    )
    tbl(
        179,
        [80, 45, 55],
        [
            ["What was tested", "Passes", "Decision rule"],
            ["Three channels across X", "252 / 256", "Full + both halves"],
            ["Three channels across Y", "252 / 256", "Full + both halves"],
            ["Three channels along Z", "0 / 256", "Full + both halves"],
            ["Middle tube toward the cap", "253 / 256", "Full depth test"],
            ["Outer tubes toward the cap", "254 / 256", "Full depth test"],
        ],
        line=9.1,
        fs=9.3,
    )
    box(
        239,
        "An orientation limit",
        "Compare the three signals at Z = −4 and +4 mm. A separate noise experiment required all three depth changes to persist in each half as well. Only 91 of 256 forward steps and 94 of 256 reversed steps met that stricter rule. Fine detail along Z remains difficult.",
        36,
    )
    c.showPage()


def limits():
    header(
        9,
        "Qualification",
        "What would count as success?",
        "Define the row of interest, dimensions and tolerances before seeing the image. Keep the signed reconstruction. Do not select the best-looking slice after the scan.",
    )
    tbl(
        60,
        [48, 132],
        [
            ["Check", "Required evidence"],
            ["Liquid signal", "Timed echo, empty holder, two echo delays and a new placement"],
            [
                "Position",
                "Fit five measured placements, then check a sixth within 0.25 mm per axis",
            ],
            ["Bright channels", "Three peaks within 0.4 mm of the measured centres"],
            ["Signal", "Each peak at least 3σ high with 2σ prominence"],
            ["Gaps", "Each valley at most 70% of the lower peak and at least 3σ below it"],
            ["Repetition", "Whole scan, alternating halves and a fresh independent loading"],
            [
                "Controls",
                "Middle absent, single channel and uniform fill must fail the triplet test",
            ],
        ],
        line=10,
        fs=9.2,
    )
    para(
        15,
        150,
        180,
        "σ is the estimated standard deviation of signed read noise. This screen can miss coherent interference. Inspect the raw signal and blank even when the automated check passes.",
        9.8,
        5,
        limit=163,
    )
    note(
        15,
        176,
        84,
        "Alternative with one liquid cell",
        "In a sealed 7.6 mm diameter oil volume, place three measured 1 mm nonmetallic rods at 2 mm pitch. Expect three dark dips. Run the separate dark test and repeat with just oil and with the middle rod removed.",
        limit=217,
    )
    note(
        109,
        176,
        86,
        "An isolated sphere is different",
        "A 1 mm sphere holds 0.52 µL. Three alone failed the reference check. Even with a separate 2 mm oil column, only 46 of 256 long simulations passed the complete split check for all three spheres.",
        limit=217,
    )
    box(
        229,
        "Limit any public claim to the result you actually measure",
        "A defensible result would describe separate 1 mm channels and 1 mm walls in a projection, together with the scan duration, photographed dimensions and failed controls. Establish 3D performance with more orientations, displaced depths and independent loads.",
        38,
    )
    c.showPage()


def hardware():
    header(
        10,
        "Hardware hold",
        "Why the order is still on hold",
        "One two-layer console drives two identical two-layer gradient plates. The saved hardware is unchanged. The new firmware increases the number of RF pulses per shot and can use longer gradient pulses.",
    )
    image(OLD / "boards.png", 15, 56, 180, 94)
    note(
        15,
        161,
        84,
        "Supply and placement",
        "Resolve U4 flash lifecycle and verify the exact part. Check all 152 console placements and the one fitted header per plate in the fab’s production preview. Confirm a traceable lot of 64 matching 10 mm magnets plus spares.",
        limit=199,
    )
    note(
        109,
        161,
        86,
        "Electrical loads",
        "R51 and R54 reach about 1.28 W and 2.23 W during modeled upper-bound pulses. Their continuous ratings are 1 W and 2 W. Verify pulse ratings, actual current and temperature. RF tank voltage can reach tens of volts.",
        limit=199,
    )
    rule(15, 206, 195)
    para(
        15,
        214,
        180,
        "The CAD session reports stale links. Reconcile unsaved edits with the stored export before manufacture. Prove the fit, shims, retention pin and guard without magnets. The machine has no independent interlock or angle sensor.",
        10,
        5.25,
        limit=232,
    )
    box(
        237,
        "Specialist supervision required",
        "Permanent magnets can trap fingers, shatter or interfere with implants. Use a restrained fixture and protective barrier. Keep away from people with implanted or body-worn medical devices. Isolate USB and DC and verify discharge before touching any wiring or adjusting the mechanism.",
        38,
    )
    c.showPage()


def checklist():
    header(
        11,
        "Bench record",
        "Record the decision",
        "Read BENCH.md and the archived build and safety guides first. This sheet accompanies a supervised test. Record failures as well as successes. A software pass cannot authorize power or a purchase.",
    )
    for i, (label, helptext) in enumerate(
        [
            ("Identity", "Board IDs, firmware hash, operator and date"),
            ("Fixture", "Pack orientation, bore, retention and dummy loading"),
            ("Field", "Signed B₀, centre frequency, linewidth and drift"),
            ("Electronics", "Rail limits, current, RF peak, pulse rating and temperature"),
            ("Calibration", "90° width, measured step ratio and signed direction if used"),
            ("Reference", "Blank, liquid echo at both delays and detector headroom"),
            ("Scale", "Held-out error, surveyed ID, pitch, gap and uncertainty"),
            ("Acquisition", "Run path, preset, actual time, raw digest and flags"),
            ("Result", "Peak positions, smaller dip, odd and even checks"),
            ("Controls", "Missing middle, blank, uniform fill and new loading"),
        ]
    ):
        y = 59 + 18.1 * i
        text(15, y, label, 10.5, "B", INK)
        text(56, y, helptext, 9.5, "R", GRAY, maxw=139)
        rule(15, y + 11.5, 195)
    text(15, 247, "Decision", 10.7, "B", INK)
    for x, s in [(51, "Hold"), (88, "Repeat"), (130, "Document result")]:
        rect(x, 243.5, 4, 4, None, GRAY, 0.3)
        text(x + 7, 247, s, 10, "M", INK)
    para(
        15,
        260,
        180,
        "For the evidence behind the tables, open VALIDATION.md. The program and print files are in the release package. Simulations stay separate from captured scans. Do not leave a prototype running while asleep.",
        9.7,
        5.15,
        limit=274,
    )
    c.showPage()


def pdf(name):
    global c
    c = canvas.Canvas(str(MEDIA / (name + ".pdf")), pagesize=A4, invariant=1, pageCompression=1)
    c.setTitle(
        "Desktop MRI   /   " + ("1 mm design study" if name == "guide" else "Registration at 100%")
    )
    c.setAuthor("Desktop MRI project")


if __name__ == "__main__":
    pdf("guide")
    for f in [
        cover,
        decisions,
        puzzle,
        diagram,
        alignment,
        acquisition,
        reliability,
        thicker,
        limits,
        hardware,
        checklist,
    ]:
        f()
    c.save()
    pdf("alignment")
    alignment(True)
    c.save()
