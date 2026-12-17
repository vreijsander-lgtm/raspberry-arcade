# Star-hull case for the host Pi 🛰️

A 3D-printable case for the arcade's **host Raspberry Pi** (a **Raspberry Pi 4 Model B**, the
same board as in the cabinets). It's styled like a space-opera starship hull, with panel
lines, armour plates, rivets, corner towers, a turbine intake and greebles. It's an original
design, with no logos, lettering or copies of any film's ship or droid.

![The case, base and lid together](host_case_preview.png)

| File | What it is |
|------|------------|
| [host_case_base.stl](host_case_base.stl) | the hull: the Pi screws onto 4 standoffs (9 mm tall) inside |
| [host_case_lid.stl](host_case_lid.stl) | the top deck: screws onto the 4 corner towers |
| [host_case_addon_standoffs.stl](host_case_addon_standoffs.stl) | 4 add-on standoffs, **only** for a base printed before 17 Dec 2026 (see below) |
| [make_host_case.py](make_host_case.py) | the source: every size is a setting at the top; it checks the fit and writes the STLs |

Outside size: **about 107 x 76 x 35 mm** with the towers and lid (the hull itself is
96.8 x 65.3 mm).

## Every port can be reached

| Side | Openings |
|------|----------|
| USB / Ethernet end | one window for both USB stacks (4 x USB-A), one for Ethernet |
| Front edge | USB-C power, a bay for both micro-HDMI plugs, the 3.5 mm audio jack |
| microSD end | a notch for the card (also open underneath, so you can push it with a fingertip), a small viewport for the red / green status LEDs |
| Top (lid) | a hatch over the 40 GPIO pins, slits for the camera (CSI) and display (DSI) ribbon cables |

Cooling: a turbine grille over the processor (it takes a **30 x 30 mm 5 V fan**, screwed
under the lid through the 4 holes in the ring), a vent bank over the USB / network chips,
vent slots in three walls and in the floor. A small heatsink on the processor (up to 10 mm
high) fits with the fan.

Mounting: two **keyhole slots** in the bottom, 67 mm apart, let you hang it on two screws
(head 8 mm or less) in a wall. Hung that way, the GPIO hatch is at the top and the power
and HDMI cables hang down.

## Printing

- **No supports.** Print the **base** standing on its bottom and the **lid** with its flat
  underside on the bed (the greebles face up). Both come out of the STLs that way.
- PLA or PETG, 0.2 mm layers, **3 walls / perimeters**, 15-20 % infill.
  The walls are 2.4 mm, which is 6 lines of a 0.4 mm nozzle.
- The tops of the wall openings are short bridges (the USB window is the longest, 34 mm).
  They print fine with normal bridge settings.
- Each part fits a small printer bed and takes roughly 2-3 hours.

## What you need

- 4 x **M2.5 screws, 6 mm** (self-tapping, like the ones for the cabinet's Pi), or M2.5 bolts
  from underneath with nuts on top. The standoff holes go right through the floor and
  have a small funnel at both ends, so a screw finds the hole and starts straight. The
  corner-tower holes for the lid have the same funnel.
- 4 x **M3 screws, 8-10 mm**, self-tapping, for the lid. They go into the corner towers.
- Optional: a 30 x 30 x 7 mm 5 V fan + 4 screws (the ones that come with the fan), a small
  heatsink for the processor.

## Putting it together

1. Put the microSD card in the Pi first, or push it in later through the notch.
2. Lower the Pi **straight down** into the base, ports towards their openings, until it
   sits on the 4 standoffs. Screw it down with the M2.5 screws.
3. *(Fan)* Screw the fan under the lid, label side towards the Pi. It then blows cool air
   in through the grille onto the processor, and the warm air leaves through the wall
   vents. Plug its wires into GPIO pin 4 (5 V) and pin 6 (GND).
4. Put the lid on and screw it into the 4 corner towers with the M3 screws. Don't
   over-tighten them in plastic.

## Printed the base before 17 Dec 2026? Add the standoffs

Bases made before 17 December 2026 came out with **no standoffs**: a bug in the script cut
them away with the inside of the hull. In those bases the Pi lies flat on the floor, about
5 mm too low, so the ports don't line up with their openings. You don't need to reprint
the base. Print [host_case_addon_standoffs.stl](host_case_addon_standoffs.stl) instead (4
small parts, about 10 minutes, no supports, flat top on the bed as the file has them).

1. Push the peg of each add-on standoff into one of the 4 small holes in the floor. A drop
   of superglue under the foot keeps it in place.
2. Put the Pi on top and screw it down with 4 x **M2.5 x 6 mm** self-tapping screws.

They are exactly 5 mm tall: the height those older bases' port openings were made for.
They make the Pi 5 mm higher than it is now and line every port up. Don't make them
taller, because the micro-HDMI and USB plugs would then catch on the top of their openings.

If the peg is too tight for the hole, sand it a little or lower `RETRO_PEG` in the script.

## Changing it

Install the two packages once, then run the script:

```
pip install manifold3d numpy
python make_host_case.py
```

It first checks the fit, then writes both STL files. You can also run
`python make_host_case.py --check` to check only. The check makes sure that:

- the Pi really rests on its 4 standoffs (and not on the floor),
- the board and every connector have room inside the hull,
- the Pi can be lowered in straight from above,
- every plug (USB-A, RJ45, USB-C, micro-HDMI, audio, the card) can slide in from outside
  to its socket,
- the lid and the fan don't hit anything.

It prints how much room each one has.

Connector positions come from Raspberry Pi's official **Pi 4 Model B mechanical drawing**,
measured straight from the drawing. These are: USB-C at 11.2 mm, micro-HDMI at 26.0 and
39.5 mm, audio at 54 mm, USB at 9 and 27 mm, and Ethernet at 45.75 mm. How far a connector
sticks out past the board can differ a little from board to board, so every opening has
0.3-0.7 mm to spare around the plug. If a plug is tight, raise `CLEAR` or the opening in
`OPENINGS` and run the script again.

Settings you might want to change, all at the top of the script:

| Setting | What it does |
|---------|--------------|
| `FAN = False` | no fan screw holes (the grille stays) |
| `GPIO_HATCH = False` | closes the hatch over the GPIO pins |
| `RIBBON_SLITS = False` | closes the camera / display ribbon slits |
| `KEYHOLES = False` | no wall-mount keyholes |
| `HEADROOM` | more room for a taller heatsink or fan |
| `WALL` | wall thickness |

> **Pi 5?** This case is for the **Pi 4B**. A Pi 5 has its ports in different places, a
> power button, and no audio jack, so it doesn't fit as-is.
