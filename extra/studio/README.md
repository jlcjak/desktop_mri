# Studio files

For immediate viewing use [the offline start page](../../START-HERE.html). Each film is 15 seconds of silent 1920 × 1080 H.264 video at 30 frames per second. A suitable caption for the public clip is “Desktop MRI concept. Simulated mechanism and ideal leaf reconstruction. No measured scan yet.”

| Presentation | Scene | Motion |
|---|---|---|
| [Leaf](../media/desktop-mri.mp4) | [indexer.blend](indexer.blend) | A fixed side camera and moving drive. The leaf and ideal volume on the right are separate compositing elements. |
| [Cutaway](../media/inside.mp4) | [cutaway.blend](cutaway.blend) | Camera moves past the shaft, coupling and rotating insert. The viewing plane is a render effect. |
| [Loading](../media/loading.mp4) | [loading.blend](loading.blend) | Scripted placement and closing of the shells. Motor indexing begins at 9 s. Shows the undrilled blanks. Read the [shop detail](../build/retention.pdf) before any mechanical test. |
| [Parts](../media/parts.png) | [inventory.blend](inventory.blend) | Still layout with groups of printed and purchased parts. Leads are representative. |
| [Hardware geometry](hardware.blend) | [Input identities](hardware-inputs.json) | Library of mesh assets derived from the SolidCraft parts and two KiCad GLB files. Use the [STEP](../../mech/motorized_open.step) for the assembly reference. |

The three scenes store their own animation keys. The [full frame comparison](../engineering/results/frame-audit.json) evaluated every frame from 1 to 450 against the [poses](../design/placements.json), [motion record](../engineering/results/movement.npz) and loading trajectory. The physical machine must be tested separately. The films compress the demonstration to show movement. A real pulse sequence holds the specimen stationary while acquiring data.

## Source and scope

The scenes and [frame checker](motion_audit.py) were verified with Blender 5.3. Scene construction scripts are designed for the Blender integration, with `project` set to the project root and `view` set to this folder with a trailing slash. They reference a working render cache in the user's home directory. The finished movies, stored scenes and offline viewers can be opened without that cache. The rendering intermediates and individual frame sequences are excluded from the package.

The [ideal volume](../engineering/results/ideal-volume.npz) has 121 samples along each dimension. [ray.py](ray.py) and [volume.cpp](volume.cpp) create new volume views, 150 per turn. [compose.cpp](compose.cpp) combines them with the hardware and leaf views. An off-axis leaf makes the specimen thickness visible. The 7 × 7 × 7 [simulation](../scan-lab.html) is more representative of the intended acquisition. Even that prediction assumes successful calibration, signal recovery and indexing.
