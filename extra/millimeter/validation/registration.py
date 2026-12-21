"""Check the real vector geometry in the exported PDFs, using only Python."""

from pathlib import Path
import re, base64, zlib


def streams(raw):
    for block in re.findall(rb"stream\r?\n(.*?)endstream", raw, re.S):
        try:
            yield zlib.decompress(base64.a85decode(block.strip(), adobe=True)).decode("latin1")
        except (ValueError, zlib.error):
            continue


def registration(file):
    raw = Path(file).read_bytes()
    if not raw.startswith(b"%PDF"):
        raise ValueError("Missing PDF")
    pages = len(re.findall(rb"/Type\s*/Page\b", raw))
    sheets = [s for s in streams(raw) if "(100 mm horizontal)" in s]
    if len(sheets) != 1:
        raise ValueError("Expected a single alignment sheet")
    sheet = sheets[0]

    def arrays(expr):
        return [tuple(float(t) * 25.4 / 72 for t in items) for items in re.findall(expr, sheet)]

    lines = arrays(r"n ([\d.]+) ([\d.]+) m ([\d.]+) ([\d.]+) l S")
    boxes = arrays(r"n ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re S")

    def require(seq, expected):
        if not any(
            all(abs(a - b) < 0.0002 for a, b in zip(row, expected, strict=True)) for row in seq
        ):
            raise ValueError(f"Print geometry differs at {expected}")

    require(lines, (22, 297 - 65, 122, 297 - 65))
    require(lines, (181, 297 - 65, 181, 297 - 115))
    require(lines, (78, 297 - 89, 78, 297 - 112))
    require(boxes, (22, 297 - 108.8, 120.4, 15.8))
    require(boxes, (71.4, 297 - 104, 13.2, 6.2))
    require(boxes, (162.1, 297 - 154.5, 11.8, 9.0))
    # Quarter-circle curves start at their rightmost point.
    circles = arrays(r"n\s+([\d.]+) ([\d.]+) m\s+[\d.]+ [\d.]+ [\d.]+ [\d.]+ ([\d.]+) ([\d.]+) c")

    def circle(x, y, r):
        require(circles, (x + r, 297 - y, x, 297 - y + r))

    for delta in (-2, 0, 2):
        for r in (0.5, 1.0):
            circle(33 + delta, 150, r)
        circle(124 + delta, 150, 0.5)
    for x in (-3, -1, 1, 3):
        for y in (-3, -1, 1, 3):
            for r in (0.5, 1):
                circle(77 + x, 150 + y, r)
    circle(124, 150, 3.8)
    circle(168, 150, 7.9)
    for j, (y, z) in enumerate([(0, 0), (-2.2, 0), (2.2, 0), (0, -2.2), (0, 2.2), (1.6, -1.6)]):
        circle(27 + 31 * j + y, 201 - z, 1.0)
    return pages


if __name__ == "__main__":
    for file in ("guide.pdf", "alignment.pdf"):
        print(
            file,
            registration(Path(__file__).resolve().parents[1] / "media" / file),
            "pages. Both scale bars, registration, pack limits, 1 mm and 2 mm diameters and calibration positions checked.",
        )
