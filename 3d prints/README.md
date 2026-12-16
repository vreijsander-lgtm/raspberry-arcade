# 3D prints 🖨️

Everything for the arcade that you can 3D print.

| Folder / file | What it is |
|---------------|------------|
| `cabinet_*.stl`, [make_cabinet.py](make_cabinet.py) | the mini arcade **cabinet**: flat panels that click together, with a Raspberry Pi 4B, the 7" screen, the joystick and 2 buttons inside. `make_cabinet.py` makes the STLs (plain Python, no packages); how to print and build it is at the top of that file. `cabinet_all_plates.3mf` has all the panels laid out on plates. |
| `test_*.stl` | small test prints for the cabinet: check the click fit, the control holes, the screen and the Pi standoffs before printing the big panels |
| [host_case/](host_case/README.md) | a **star-hull case for the host Pi** (Raspberry Pi 4B): base + lid, every port reachable, vents and room for a 30 mm fan, wall-mount keyholes |
