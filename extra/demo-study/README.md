# A hollow fruit in the 36 mT scanner

All images here come from artificial objects and simulated signals. No hardware configuration has changed. [Raspberry film](raspberry.mp4) · [Whole olive film](olive.mp4) · [Short vs long](timing.png) · [All candidates](candidates.png)

## Suggested reveal

A picked [raspberry](https://extension.oregonstate.edu/catalog/ec-1306-growing-raspberries-your-home-garden) has an open hollow core. Select a small, intact one about 12–13.5 mm wide with an opening near 7 mm. The assumed shape is 14 mm long. Center it along the bore, opening toward the cap. The 15.8 mm channel must accommodate the **entire** closed, secured, leakproof holder. Reject anything that needs squeezing. Follow the [build guide](../build/build-guide.pdf) for unpowered loading and positive retention. Keep the order on hold until [review issues](../../.backplane/review.md) are cleared. A verified water echo and repeatable position test come before fruit.

Start with an end projection. Expect a bright ring. Then step through the reconstructed volume from the open end. The hole closes near the tip. Split the real berry along the axis afterward to compare it with the middle slice. A smaller cavity or one filled with juice can look different. A robust practice object is a 12.7 × 14 mm cucumber cylinder with a 6.4 mm blind hole offset 0.9 mm, leaving about 4 mm of material at one end. Compare with an uncut plug.

An intact 13 × 16 mm olive with a modeled 6.7 × 11.3 mm pit makes a more surprising blind test. The [contrast sweep](pit.json) shows how much the result depends on the unknown pit signal. At 35% of the flesh signal 59/60 trials gave a dark center. At 55% only 2/60 did. Intensity is a made-up contrast parameter. Published [table olive imaging](https://open.metu.edu.tr/handle/11511/30817) used 3 T, far from the field here. Avoid inferring pit dimensions precisely from the image.

## Signals and limits

| Minimum time | Angles × across × along | What the image shows |
|---|---|---|
| 23.4 min | 12 × 13 × 1 | Looking down the core, integrated through depth |
| 29.25 min | 1 × 13 × 15 | Fixed side projection with overlapping walls |
| 73.5 min | 10 × 7 × 7 | Existing coarse volume preset |
| 468 min | 16 × 13 × 15 | Finer volume, 20 mm transverse and 24 mm axial field of view |

Six pairs at 0.75 seconds per shot. Add transfers, settling and setup. The overnight nominal spacing is 1.54 × 1.54 × 1.60 mm. The central point response of the **linear** reconstruction at half maximum is 2.51 × 2.51 × 2.42 mm before and 2.70 × 2.70 × 2.65 mm after 0.55 mm Gaussian smoothing. This is a noise-free reference. The overnight displays instead use the [nonlinear reconstruction](../leaf-study/refine.py) without a shape template. Its response is contrast dependent. The interpolated displays and the 25 × 25 × 29 numerical grid cannot establish true resolution.

[Noise trials](controls.json) compare mean reconstructed signal within radius 1.55 mm to the 4–5.2 mm ring, using the projection or central three reconstructed planes. A ratio under 0.5 counts as dark. [Side projections](side.json) have a separate, less stringent criterion. Noise draws use a fixed simulated magnet pack, position, invented geometry and tissue contrast (T1 0.8 s, T2 55 ms). The pictures use noise seed 626. The same geometry is reused across draws. The model omits drying, motion within the holder, distortions from material boundaries, long-term drift, and external interference. No trial frequency is a prediction of success on hardware.

To rerun offline with the [engineering requirements](../engineering/requirements.txt), run study.py, controls.py, side.py, short.py, olive.py, plot.py and compare.py in order. The last two require FFmpeg with libx264. No USB access is needed. The NPZ files hold complex noiseless and noisy simulations with JSON parameters. Brightness is independently scaled between views. The animation holds its cross-section scale fixed as the viewing plane moves.
