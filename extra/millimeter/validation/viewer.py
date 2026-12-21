"""Embed simulated complex frequency data for an offline, interactive reader."""

from mm_study import Cal, OUT, Path, Plan, json, np, scale
from export_view import pack_waves


def group(label, title, body, items, **kw):
    return dict(
        label=label,
        title=title,
        body=body,
        items=[dict(key=k, label=l, note=n) for k, l, n in items],
        **kw,
    )


groups = [
    group(
        "01   Rods in oil",
        "Can you see three dark features?",
        "One oil-filled cell surrounds three nonmetallic rods, each 1 mm across. The rods displace liquid. A dark centre should disappear if the middle rod is removed.",
        [
            (
                "detail-void-rods",
                "Three rods",
                "All 256 simulated stationary runs passed the three-dip test on both halves. This assumes the rods contribute no signal.",
            ),
            (
                "detail-void-missing",
                "Two only",
                "The middle rod is gone. None of the 256 simulated runs met the three-rod criterion.",
            ),
            (
                "detail-void-blank",
                "Oil only",
                "This control keeps the oil and removes every rod. All three dips should disappear. The image retains its normal noise and nonuniformity.",
            ),
        ],
        white=0.14,
    ),
    group(
        "02   Hidden pattern",
        "What’s inside the pack?",
        "Sixteen tubes sit on a 2 mm grid. Only some hold oil. Every bright channel is 1 mm across and 8 mm long. The scan combines the signal along each tube.",
        [
            (
                "pattern-scout",
                "15 min",
                "107 of 512 complete patterns passed at this speed. This example shows why recognizing a shape is easier than confirming every cell.",
            ),
            (
                "pattern-detail",
                "75 min",
                "All 512 random patterns passed the full and split tests in this model. The same test with twice the noise passed 273 of 512.",
            ),
        ],
        choice=1,
        row=3.0,
        white=0.087,
    ),
    group(
        "03   Three channels",
        "Can you see both gaps?",
        "The test uses three 1 mm oil channels with 1 mm of wall between them. The stationary view looks along the channels. The 3D runs use a reoriented pack and 18 motor stops.",
        [
            (
                "detail-z",
                "75 min · fixed",
                "The strongest simple test. All 256 repeats passed on one modeled assembly, including both halves.",
            ),
            (
                "end-x",
                "1 h 47 min · end",
                "This motorized view sums along Z. It does not separate depths. All 256 repeats passed both halves.",
            ),
            (
                "volume-x",
                "7 h 59 min · 3D",
                "The centre slice misses the required gap contrast in this example. In the separate split test, 57 of 256 repeats passed all three profiles.",
            ),
            (
                "deep-x",
                "15 h 50 min · 3D",
                "More repeats, same spatial encoding. The centre profile passes here. In the separate split test, 214 of 256 repeats passed all three profiles.",
            ),
        ],
    ),
    group(
        "04   Depth",
        "Can you tell which tube is closer?",
        "The middle oil column is 3 mm closer to the cap than its neighbours. Move through Z from −4 to +4 mm. Switch to XZ to see the three lengths together.",
        [
            (
                "volume-step",
                "7 h 59 min",
                "Only 33 of 256 repeats cleared the strict three-position depth check. A noisy slice can be misleading.",
            ),
            (
                "deep-step",
                "15 h 50 min",
                "170 of 256 repeats cleared the depth check. The model found the correct order far more often with the extra averages.",
            ),
            (
                "deep-step-reversed",
                "Reversed",
                "The outer columns are now closer to the cap. The test identified this reversed order in 188 of 256 repeats.",
            ),
        ],
        choice=1,
        depth=-4.0,
        white=0.011,
    ),
    group(
        "05   Negative controls",
        "What does a false peak look like?",
        "A result should change with the sample. These projections use the same scan settings, display brightness and noise realization. The positions of the gaps never enter the reconstruction.",
        [
            (
                "detail-z",
                "Three",
                "The full and split tests require three peaks, each within 0.4 mm of its surveyed centre, and a clear dip in both gaps.",
            ),
            (
                "detail-fixed_gap",
                "Middle dry",
                "The middle channel is dry. In the split experiment 7 of 256 full profiles appeared to pass. None also passed both halves.",
            ),
            (
                "detail-fixed_one",
                "One only",
                "Only the centre tube contains oil. The surrounding ripples come from limited spatial sampling and read noise.",
            ),
            (
                "detail-fixed_filled",
                "Solid fill",
                "A single 4.8 mm liquid cylinder replaces the three narrow ones. It should not yield three separate peaks.",
            ),
        ],
        choice=1,
        white=0.114,
    ),
    group(
        "06   Oil or water",
        "Why liquid choice matters",
        "The same channel geometry can give very different results. The oil model recovers quickly between excitations. This water model has a 3 s recovery time and needs longer pauses.",
        [
            (
                "detail-z",
                "Oil · 75 min",
                "The nominal oil signal is strong enough for the stationary three-channel test. Its relaxation constants are assumed.",
            ),
            (
                "detail-fixed_water",
                "Water · 75 min",
                "Rejected. None of the 256 runs cleared both the peak and approximate reference criteria. This image is for diagnosis only.",
            ),
            (
                "water-fixed_water",
                "Water · 3 h 44 min",
                "A 1.75 s repetition interval restores signal. 240 of 256 simulated runs met the full and split checks.",
            ),
        ],
        white=0.087,
    ),
    group(
        "07   Tiny objects",
        "A 1 mm sphere is harder",
        "Three separate oil spheres provide much less signal than long channels. A larger tube above the row supplies a phase reference. Its signal remains in the image. All three examples use the long 3D schedule.",
        [
            (
                "deep-local-three",
                "Spheres",
                "Each 1 mm sphere holds just 0.52 microlitres. Only 46 of 256 repeats passed all three profiles. Without the large tube the phase reference failed.",
            ),
            (
                "deep-local-missing",
                "Two only",
                "The middle sphere is absent. None of 256 repeats passed the full and split tests together.",
            ),
            (
                "deep-local-cubes",
                "Cubes",
                "A 1 mm cube holds nearly twice as much as a 1 mm sphere. 174 of 256 repeats passed the full and split checks.",
            ),
        ],
        white=0.011,
    ),
    group(
        "08   A plant sample",
        "A possible second demonstration",
        "This invented pepper cross-section has a hollow centre, a 1.3 mm wall and a narrow rib. The shape and tissue response are assumptions. Real produce may look very different.",
        [
            (
                "produce-pepper",
                "Pepper",
                "About 100 minutes in a stationary projection. Compare the cavity with a solid piece of the same outline.",
            ),
            (
                "produce-filled",
                "Solid control",
                "The cavity has been filled in the simulation. All acquisition settings are unchanged.",
            ),
            (
                "produce-short",
                "Weaker tissue",
                "The tissue has a shorter transverse relaxation time and lower signal density. The interior detail is less distinct.",
            ),
        ],
        white=0.061,
    ),
    group(
        "09   Thicker slices",
        "More contrast across the bore",
        "The 7 h 35 min scan keeps 0.94 mm ideal in-plane width and uses 1.82 mm through the slice. Every example here has the same settings. Compare the three X channels with the Z row on the XZ plane.",
        [
            (
                "slices-step",
                "Depth test",
                "The middle column is 3 mm closer to the cap. The full-scan depth test found this order in 253 of 256 noise trials. A separate stricter test also required both halves. It passed 91 of 256 times. Try the depth slider or switch to XZ.",
            ),
            (
                "slices-step-reversed",
                "Reversed",
                "The outer pair is now closer to the cap. The full-scan test found this order in 254 of 256 trials.",
            ),
            (
                "slices-x",
                "X row",
                "The middle slice resolved the three 1 mm channels and both gaps in 252 of 256 full and split trials. This flat control showed no meaningful depth step.",
            ),
            (
                "slices-gap",
                "Middle dry",
                "The centre tube has no liquid. None of the 256 trials passed the three-channel test on the full scan and both halves.",
            ),
            (
                "slices-z",
                "Z row",
                "Switch to XZ or YZ. The same row is now along Z. All 256 repeats failed the three-channel test in this orientation. The 1.82 mm axial response blends the features.",
            ),
        ],
        white=0.0185,
    ),
]


def waves(key):
    with np.load(OUT / (key + ".npz"), allow_pickle=False) as data:
        k = data["kspace"]
        m = json.loads(str(data["metadata"]))
    assert m["origin"] == "simulated"
    p, c = Plan(**m["plan"]), Cal(**m["cal"])
    sd = m.get("noise_mV", m.get("example", {}).get("std_mV"))
    if sd is None:
        std = json.loads((OUT / "trials.json").read_text())["cases"]["detail-z"][
            "sigma_single_echo_mV"
        ]
        sd = float(scale(p) * std)
    return pack_waves(k, p, c, sd, rotate=not key.startswith(("pattern-", "produce-")))


def build():
    D = Path(__file__).parent
    records = {e["key"]: waves(e["key"]) for row in groups for e in row["items"]}
    pack = dict(families=groups, data=records, initial=1)
    data = json.dumps(pack, separators=(",", ":"), ensure_ascii=False)
    assert "</script" not in data.lower()
    text = (D.parent / "host/viewer.template").read_text()
    assert text.count("___ACQUISITIONS___") == 1
    result = text.replace("___ACQUISITIONS___", data)
    (D.parent / "VIEW.html").write_text(result)
    print(len(records), "cases and", len(result.encode()), "bytes")


if __name__ == "__main__":
    build()
