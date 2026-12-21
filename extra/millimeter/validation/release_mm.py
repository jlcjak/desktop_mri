#!/usr/bin/env python3
"""Check or package this snapshot locally on Python 3.11+. No external access.
By default only checks. Reuse the archived model's input allow-list and ZIP writer.
Only explicitly enumerated mm-2 files enter the package. Excludes real captures.
"""

from pathlib import Path
import argparse, re, sys, json, base64, struct, hashlib, zipfile
from registration import registration

HERE = Path(__file__).resolve().parent
MM = HERE.parent
ROOT = MM.parents[1]
OUT = MM / "output"
sys.path.insert(0, str(MM.parent / "engineering"))
import release as old

require = old.require
sha = old.sha
js = old.js
NAME = ROOT / "extra" / "desktop-mri-millimeter.zip"


def extent():
    rec = js(OUT / "verification.json")
    approved = {OUT / "verification.json"}
    for name, value in rec["sha256"].items():
        rel = Path(name)
        require(
            not rel.is_absolute()
            and ".." not in rel.parts
            and not any(s.startswith(".") for s in rel.parts),
            "Unsafe path",
        )
        f = ROOT / rel
        require(
            f.resolve() == f and f.is_file() and f.stat().st_size > 0 and sha(f) == value,
            "Source digest changed " + name,
        )
        if f.is_relative_to(MM) or name in ("START-MM.html", "MILLIMETER.md"):
            approved.add(f)
    require(
        not any(f.name in ("wire.bin", "run.json", "measurements.npz") for f in approved),
        "Private capture",
    )
    require(
        ROOT / "START-MM.html" in approved and ROOT / "MILLIMETER.md" in approved, "Entry points"
    )
    return approved


def scan_reader(files):
    s = (MM / "VIEW.html").read_text(encoding="utf-8")
    data = re.search(r'<script type="application/json" id="archive">(.*?)</script>', s, re.S)
    v = json.loads(data[1])
    families = v["families"]
    choices = {k["key"] for f in families for k in f["items"]}
    require(
        choices == set(v["data"]) and len(choices) == 28 and len(families) == 9, "Viewer coverage"
    )
    for key, case in v["data"].items():
        require(OUT / (key + ".npz") in files, "Missing complex data " + key)
        n = case["nt"] * case["angles"]
        for field, size in [("v", n * case["nz"] * 8), ("xy", n * 8), ("z", case["nz"] * 4)]:
            require(len(base64.b64decode(case[field], validate=True)) == size, key + " " + field)
    require("___ACQUISITIONS___" not in s and "Simulation only" in s, "Viewer marker")
    for value in re.findall(
        r'(?:href|src)="([^"]+)"', (ROOT / "START-MM.html").read_text(encoding="utf-8")
    ):
        url, _, target = value.partition("#")
        require(ROOT / url in files, "Broken start page link " + value)
        if target:
            require(target in choices, "Unknown experiment " + target)
    print(
        len(choices),
        "embedded scans in",
        len(families),
        "groups. Start-page links and complex array sizes checked.",
    )


def hardware():
    h = js(OUT / "hardware.json")
    for f, d in h["sha256"].items():
        require(sha(ROOT / f) == d, "Hardware changed " + f)
    for name, n in [("console", 161), ("gradient", 3)]:
        b = h["boards"][name]
        require(
            b["footprints"] == b["symbols"] == len(b["records"]) == n and not b["differences"],
            name + " readback",
        )
        require(
            b["records"] == old.records("readback")["boards"][name]["records"],
            name + " compared to saved readback",
        )
        spec = js(ROOT / "boards" / name / (name + ".fab.json"))
        require(spec["options"]["layers"] == 2, "Two-layer requirement")
    raw = (MM / "host/millimeter.uf2").read_bytes()
    require(
        len(raw) == 171 * 512
        and hashlib.sha256(raw).hexdigest()
        == "10f3ef76deacf7d4b7d7c1d8d44c75b0bc81441c871b731035d498f4d5a9bc7a",
        "Firmware image changed",
    )
    for i in range(171):
        require(
            struct.unpack_from("<8I", raw, 512 * i)
            == (0x0A324655, 0x9E5D5157, 0x2000, 0x10000000 + i * 256, 256, i, 171, 0xE48BFF56)
            and raw[512 * i + 508 : 512 * i + 512] == bytes.fromhex("306fb10a"),
            "UF2 framing",
        )
    for file, pages in [("guide.pdf", 11), ("alignment.pdf", 1)]:
        require(registration(MM / "media" / file) == pages, "Registration " + file)
    for item, key in [("depth", "cine"), ("slices", "slices-cine")]:
        report = js(OUT / (key + ".json"))
        require(
            report["origin"] == "simulated"
            and report["rate"] == 30
            and report["length_s"] == 15
            and len(report["plane_mm"]) == 450,
            "Cine " + key,
        )
        require((MM / "media" / (item + ".mp4")).stat().st_size > 1000000, "Film " + item)
    print(
        "14 hardware references, 171 UF2 blocks, two films and both PDF registration sheets checked."
    )


def evidence(files):
    records = js(OUT / "repeat.json")["cases"]
    for case, expected in {
        "detail-z": 256,
        "detail-fixed_gap": 0,
        "end-x": 256,
        "volume-x": 57,
        "deep-x": 214,
    }.items():
        require(
            records[case]["all_with_reference_approx"] == expected, "Check split evidence " + case
        )
    s = js(OUT / "slices.json")["cases"]
    for case, expected in {"x": 252, "y": 252, "z": 0, "gap": 0, "filled": 0}.items():
        require(s[case]["split"]["all_with_reference_approx"] == expected, "Thicker slices " + case)
    require(
        s["step"]["depth"]["forward"] == 253
        and s["step-reversed"]["depth"]["reversed"] == 254
        and not s["x"]["depth"]["forward"],
        "Depth screen",
    )
    p = js(OUT / "patterns.json")["data"]
    for a, b, n in [
        ("detail-nominal", "1.0", 512),
        ("scout-nominal", "1.0", 107),
        ("detail-nominal", "2.0", 273),
        ("detail-misplaced", "1.0", 408),
        ("detail-misplaced", "surveyed 1.0", 512),
    ]:
        require(p[a][b]["split_consensus"]["entire_correct"] == n, a + b)
    rehearsal = js(OUT / "rehearsal.json")
    require(
        rehearsal["origin"] == "emulated"
        and len(rehearsal["test_jobs"]) == 12
        and not rehearsal["physical_release"]
        and rehearsal["positive_and_control_screen"],
        "Commissioning",
    )
    total = rehearsal["total_frames"]
    for name in (
        ["wire-" + s for s in ("scout", "detail", "slices", "volume", "deep")]
        + ["raw-pattern", "raw-three", "raw-missing"]
        + ["depth-wire-" + s for s in ("forward", "reversed", "flat")]
    ):
        case = js(OUT / (name + ".json"))
        require(
            case["origin"] == "emulated"
            and case["raw_bytes"] == case["frames"] * 147920
            and len(case["raw_sha256"]) == 64,
            name,
        )
        if name.startswith("wire-"):
            require(case["decoded_and_replayed"] and case["output_hold"], name)
        total += case["frames"]
    for path in files:
        if path.suffix == ".npz" and path.is_relative_to(OUT):
            with zipfile.ZipFile(path) as z:
                require(
                    z.testzip() is None and all(s.endswith(".npy") for s in z.namelist()),
                    "Array container " + str(path),
                )
    print(
        total,
        "summarized emulated frames in full runs, ADC tests and commissioning. Raw temporary streams are excluded.",
    )


def verify():
    baseline = old.inputs()
    old.validate_boards()
    old.validate_build(baseline)
    old.validate_reports()
    augmented = sorted(set(baseline) | extent())
    old.validate_links(augmented)
    scan_reader(augmented)
    hardware()
    evidence(augmented)
    print("Content verification only. No measured 1 mm image. Purchase and operation on hold.")
    return augmented


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pack", action="store_true", help="write or replace the local mm-2 ZIP and its checksum"
    )
    a = parser.parse_args()
    files = verify()
    if a.pack:
        old.OUT = NAME
        old.package(files)


if __name__ == "__main__":
    main()
