# Desktop MRI animation

The camera looks at a SolidCraft export of the scanner in Blender. The console lid is hidden. A stripe and a light cue make the shaft rotation and the active probe visible. Each half turn is time compressed. The virtual leaf replaces the hidden water-channel contents in the explanatory graphic only. The scanner CAD is unchanged.

The sample is a synthetic succulent leaf with a curved surface, central rib and branches. The green image shades the modeled surface. The simulation assigns higher signal to the veins for visibility. For each of 24 one-millimetre slabs, eight depth samples are averaged and 36 parallel projections spaced by five degrees are computed. Filtered backprojection reconstructs each slice. The cyan view combines peak intensity and accumulated signal through the volume, with interpolation between slices. The display turns the reconstructed data around the long axis in the final two seconds. Values are illustrative. No tissue measurements, coil response, field errors, relaxation, noise or acquisition times have been calibrated.

## Reproduce

Run from extra/film with Blender 5.3 and an OptiX GPU, FFmpeg, IBM Plex Sans and JetBrains Mono Nerd Font. The font paths in compose.py are local. Use an empty /tmp/reel as scratch space.

```bash
mkdir -p /tmp/reel
uv venv --python 3.13 /tmp/reel/venv
uv pip install --python /tmp/reel/venv/bin/python numpy scipy pillow
~/.backplane/hub/solidcraft/0.56.0/bin/solidcraft-cli run --in ../../mech/scanner.sc --out /tmp/reel/m.obj
blender -b -t 6 -P studio.py -- 24 313
/tmp/reel/venv/bin/python leaf.py
/tmp/reel/venv/bin/python tilt.py
bash finish.sh
```

## Motor-side close-up

The text-free revision is `../Desktop-MRI-closeup.mp4`. Its fixed camera faces the carriage, index wheel and feed motor. The housing is closed and the visible parts use a neutral silver and graphite finish. The screw pitch and witness stripes are rendering details. One side shows the muted botanical model. Below it, the full simulated volume turns slowly for a comparison of the two shapes. This is a separate display rotation, independent of the shaft.

After creating the OBJ, virtual environment and reconstruction.npy with the steps above, run these commands from extra/film.

```bash
blender -b -t 6 -P close.py -- 12 301
/tmp/reel/venv/bin/python specimen.py
/tmp/reel/venv/bin/python volume.py
bash finish-close.sh
```

## Side profile for social media

The text-free 15-second loop in `../Desktop-MRI-side.mp4` uses the full side elevation, viewed from 12.5 degrees above horizontal. The carriage returns home during the final seconds. A separate volume display rotates twice around the leaf's long axis. The top and shallow side views are renderings of the same synthetic leaf. The profile rendering rounds the final 0.9 mm of the tip. The display is an idealized simulation with assigned contrast, independent of actual scanner performance.

After the OBJ export and leaf.py step above, use these commands.

```bash
blender -b -t 6 -P side.py -- 12 357
/tmp/reel/venv/bin/python specimen.py
/tmp/reel/venv/bin/python edge.py
/tmp/reel/venv/bin/python orbit.py
bash finish-post.sh
```
