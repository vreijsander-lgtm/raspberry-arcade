"""
Star-hull case for the arcade's HOST Raspberry Pi 4B - makes the STL files to 3D print.

    pip install manifold3d numpy
    python make_host_case.py            check the fit, then make the STL files
    python make_host_case.py --check    only check the fit (ports, plugs, lid), make nothing

Two parts, both print flat side down with no supports:
    host_case_base.stl   the hull: the Pi screws onto 4 standoffs, every port has an opening
    host_case_lid.stl    the top deck: a turbine grille (fits a 30 mm fan), a vent bank,
                         a hatch over the GPIO pins and slits for the camera / display ribbons
The lid screws onto the 4 corner towers with 4 M3 screws (self-tapping, 8-10 mm).

All sizes in mm. The board is drawn in the Pi's own coordinates: x along the 85 mm side
(0 = the microSD end, 85 = the USB / Ethernet end), y along the 56 mm side (0 = the edge
with USB-C, micro-HDMI and audio, 56 = the GPIO edge), z = 0 is the bottom of the case.
Positions come from the official Raspberry Pi 4 Model B mechanical drawing; how far the
connectors stick out past the board edge is a bit different from board to board, so the
openings have room to spare and --check says how much.

The look is an original space-opera hull (panel lines, armour plates, greebles, corner
towers, a turbine intake), not a copy of any film's ship, droid or logo.
"""
import math
import os
import struct
import sys

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold, OpType

SEG = 48                   # segments in a full circle

# ----------------------------------------------------------------------------
# Sizes you may want to change
# ----------------------------------------------------------------------------
WALL = 2.4                 # side walls (6 lines of a 0.4 mm nozzle)
FLOOR = 2.0                # bottom
LID_T = 2.4                # lid plate (greebles come on top of that)
CORNER_R = 3.0             # rounding of the hull's corners
GAP_LEFT = 3.0             # room between the board edge and the wall: microSD end ...
GAP_RIGHT = 4.0            # ... USB / Ethernet end (those stick out the most) ...
GAP_FRONT = 3.0            # ... USB-C / HDMI / audio edge ...
GAP_BACK = 1.5             # ... GPIO edge (nothing sticks out there)
HEADROOM = 19.0            # inside height above the board (the USB stack is 16)
CLEAR = 0.6                # extra room around every plug in its opening

STANDOFF_H, STANDOFF_D = 9.0, 6.5   # the 4 Pi standoffs (tall, so the Pi sits well clear of the floor)
PI_SCREW = 2.7             # their holes: M2.5 self-tapping (or M2.5 bolt + nut from below)
LEAD_IN = 0.8              # funnel at the top of every screw hole, so a screw finds it and starts straight
TOWER_R = 5.5              # the corner towers (octagons), where the lid screws go
CASE_SCREW = 2.6           # pilot hole in the towers for M3 self-tapping screws
CASE_SCREW_CLEAR = 3.4     # hole in the lid
CASE_SCREW_HEAD = 6.4      # counterbore for the screw head
TOWER_HOLE_DEPTH = 14.0    # how deep the pilot holes go into the towers

# Add-on standoffs for a base printed before the standoff fix (its inside floor is flat,
# with a 2.7 mm hole where each standoff should be). They plug into those holes.
RETRO_H = 5.0              # floor to the underside of the Pi: what that base's port openings expect
RETRO_D, RETRO_FOOT = 6.0, 7.5     # body and foot diameter (the foot gives the glue more grip)
RETRO_PEG, RETRO_PEG_L = 2.3, 1.6  # peg that goes into the floor hole (the floor is 2 mm)
RETRO_PILOT, RETRO_PILOT_L = 2.2, 4.4  # pilot hole for an M2.5 x 6 self-tapping screw

FAN = True                 # 4 screw holes for a 30 x 30 mm fan under the turbine grille
FAN_POS = (30.0, 31.0)     # over the processor (x, y in board coordinates)
FAN_HOLES = 24.0           # hole spacing of a 30 mm fan
FAN_SCREW = 3.2
GPIO_HATCH = True          # opening over the 40 GPIO pins (for a ribbon cable or wires)
RIBBON_SLITS = True        # slits over the camera (CSI) and display (DSI) connectors
KEYHOLES = True            # 2 keyhole slots in the bottom to hang the case on a wall
KEYHOLE_X = (9.0, 76.0)    # ... 67 mm apart, slot towards the GPIO edge (= up on the wall)

# ----------------------------------------------------------------------------
# The Raspberry Pi 4 Model B (from the official mechanical drawing)
# ----------------------------------------------------------------------------
PI_W, PI_D, PCB_T = 85.0, 56.0, 1.5
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]

# derived heights
Z_PCB_BOTTOM = FLOOR + STANDOFF_H
Z_PCB = Z_PCB_BOTTOM + PCB_T            # top of the board: port heights are measured from here
H = Z_PCB + HEADROOM                    # height of the base = underside of the lid

# inside and outside of the hull
X_IN0, X_IN1 = -GAP_LEFT, PI_W + GAP_RIGHT
Y_IN0, Y_IN1 = -GAP_FRONT, PI_D + GAP_BACK
X_OUT0, X_OUT1 = X_IN0 - WALL, X_IN1 + WALL
Y_OUT0, Y_OUT1 = Y_IN0 - WALL, Y_IN1 + WALL
TOWERS = [(X_OUT0 - 0.5, Y_OUT0 - 0.5), (X_OUT1 + 0.5, Y_OUT0 - 0.5),
          (X_OUT0 - 0.5, Y_OUT1 + 0.5), (X_OUT1 + 0.5, Y_OUT1 + 0.5)]

# The parts of the board, for the checks: (name, x0, x1, y0, y1, z0, z1), z from the board top.
# "sticks out" = how far past the board edge (x 85 / y 0 / x 0) the part reaches.
PARTS = [
    ("board",          0.0, PI_W, 0.0, PI_D, -PCB_T, 0.0),
    ("USB 2 stack",    67.5, 87.9, 1.7, 16.3, 0.0, 16.0),     # sticks out ~2.9 (drawing)
    ("USB 3 stack",    67.5, 87.9, 19.7, 34.3, 0.0, 16.0),
    ("Ethernet",       64.0, 87.9, 37.75, 53.75, 0.0, 13.6),  # sticks out ~2.9 (drawing)
    ("USB-C power",    6.6, 15.8, -1.2, 6.5, 0.0, 3.3),
    ("micro-HDMI 0",   22.2, 29.8, -1.5, 6.5, 0.0, 3.1),
    ("micro-HDMI 1",   35.7, 43.3, -1.5, 6.5, 0.0, 3.1),
    ("audio jack",     50.5, 57.5, -2.6, 12.0, 0.0, 6.2),
    ("microSD card",   -2.5, 13.0, 21.0, 35.0, -PCB_T - 1.8, -PCB_T),   # under the board
    ("GPIO header",    7.1, 57.9, 49.5, 55.5, 0.0, 8.6),
    ("heatsink (max)", 22.0, 38.0, 23.0, 39.0, 0.0, 10.0),
]

# Openings in the walls: (side, name, u0, u1, z0, z1, corner radius), u = along the wall
# (y on the left / right wall, x on the front / back wall), z from the board top.
OPENINGS = [
    ("right", "USB (both stacks)", 0.75, 35.25, -0.8, 17.0, 1.5),
    ("right", "Ethernet", 37.75, 53.75, -0.8, 14.6, 1.5),
    ("front", "USB-C power", 4.5, 17.9, -2.2, 5.5, 1.0),
    ("front", "micro-HDMI bay", 19.9, 45.6, -2.4, 5.5, 1.0),
    ("left", "status-LED viewport", 6.0, 14.0, -0.3, 2.5, 1.0),   # red / green LEDs at y 8 and 11.6
]
AUDIO = (54.0, 3.1, 4.2)          # round opening: x, z from the board top, radius
SD_SLOT = (19.0, 37.0, 0.8)       # notch for the card: y0, y1, top above the board's underside

# The plugs, for the checks: (name, side, u, z centre from board top, width, height,
# where the socket face is) - each plug must slide in from outside to its socket.
PLUGS = [
    ("USB-A plugs (2 stacked)", "right", 9.0, 8.0, 15.0, 16.0, 87.9),
    ("USB-A plugs (2 stacked)", "right", 27.0, 8.0, 15.0, 16.0, 87.9),
    ("RJ45 network plug", "right", 45.75, 6.8, 13.0, 12.0, 87.9),
    ("USB-C cable", "front", 11.2, 1.65, 12.0, 6.5, -1.2),
    ("micro-HDMI cable 0", "front", 26.0, 1.55, 11.0, 7.0, -1.5),
    ("micro-HDMI cable 1", "front", 39.5, 1.55, 11.0, 7.0, -1.5),
    ("microSD card", "left", 28.0, -PCB_T - 0.9, 11.0, 1.0, -2.5),
]
AUDIO_PLUG_R, AUDIO_FACE = 3.5, -2.6


# ----------------------------------------------------------------------------
# Little helpers
# ----------------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def rrect(x0, y0, x1, y1, r):
    """2D rectangle with rounded corners."""
    r = max(0.0, min(r, (x1 - x0) / 2 - 0.01, (y1 - y0) / 2 - 0.01))
    sq = CrossSection.square((x1 - x0 - 2 * r, y1 - y0 - 2 * r)).translate((x0 + r, y0 + r))
    return sq.offset(r, JoinType.Round, quality=SEG) if r > 0 else sq


def octagon(cx, cy, r):
    return CrossSection.circle(r, 8).rotate(22.5).translate((cx, cy))


def circle(cx, cy, r):
    return CrossSection.circle(r, SEG).translate((cx, cy))


def slot2d(x0, y0, x1, y1, w):
    """2D stadium slot from (x0, y0) to (x1, y1), w wide."""
    return CrossSection.batch_hull([circle(x0, y0, w / 2), circle(x1, y1, w / 2)])


def cone(cx, cy, z0, r0, r1, h=None):
    """Truncated cone from radius r0 at z0 to r1 at z0 + h (default: just past the top)."""
    h = h if h is not None else abs(r1 - r0) + 0.02
    return Manifold.cylinder(h, r0, r1, SEG).translate((cx, cy, z0))


def prism(cs, z0, z1):
    return cs.extrude(z1 - z0).translate((0, 0, z0))


def cyl_along(axis, a, b, r, t0, t1):
    """Cylinder along x or y from t0 to t1; (a, b) = its other two coordinates."""
    c = Manifold.cylinder(t1 - t0, r, quality=SEG)
    if axis == "x":
        return c.rotate((0, 90, 0)).translate((t0, a, b))
    return c.rotate((-90, 0, 0)).translate((a, t0, b))


def union(parts):
    parts = [p for p in parts if p is not None and not p.is_empty()]
    return Manifold.batch_boolean(parts, OpType.Add) if parts else Manifold()


def wall_span(side, inset=None):
    """(axis, t0, t1) through the wall on a side, a bit past both faces.
    With inset: only the outer `inset` mm of the wall (for recesses and grooves)."""
    if side == "right":
        return "x", (X_OUT1 - inset if inset else X_IN1 - 1.0), X_OUT1 + 2.0
    if side == "left":
        return "x", X_OUT0 - 2.0, (X_OUT0 + inset if inset else X_IN0 + 1.0)
    if side == "front":
        return "y", Y_OUT0 - 2.0, (Y_OUT0 + inset if inset else Y_IN0 + 1.0)
    return "y", (Y_OUT1 - inset if inset else Y_IN1 - 1.0), Y_OUT1 + 2.0


def wall_cut(side, u0, u1, z0, z1, r, inset=None):
    """A rounded-rectangle hole (or recess) through a wall. z are absolute here."""
    axis, t0, t1 = wall_span(side, inset)
    r = max(0.05, min(r, (u1 - u0) / 2 - 0.01, (z1 - z0) / 2 - 0.01))
    corners = [(u0 + r, z0 + r), (u1 - r, z0 + r), (u0 + r, z1 - r), (u1 - r, z1 - r)]
    return Manifold.batch_hull([cyl_along(axis, u, z, r, t0, t1) for u, z in corners])


def wall_box(side, u0, u1, z0, z1, out, into=0.0):
    """A block on the outside of a wall: sticks out `out` mm (and `into` mm into the wall)."""
    if side == "right":
        return box(X_OUT1 - into, X_OUT1 + out, u0, u1, z0, z1)
    if side == "left":
        return box(X_OUT0 - out, X_OUT0 + into, u0, u1, z0, z1)
    if side == "front":
        return box(u0, u1, Y_OUT0 - out, Y_OUT0 + into, z0, z1)
    return box(u0, u1, Y_OUT1 - into, Y_OUT1 + out, z0, z1)


def hull_outline(grow=0.0):
    """The hull seen from above: rounded box plus the 4 corner towers."""
    shape = rrect(X_OUT0 - grow, Y_OUT0 - grow, X_OUT1 + grow, Y_OUT1 + grow, CORNER_R + grow)
    for tx, ty in TOWERS:
        shape = shape + octagon(tx, ty, TOWER_R + grow)
    return shape


def stepped(cs_at, z0, z1, d0, d1, steps=4):
    """Stack of thin slices whose outline goes from offset d0 to d1: a printable chamfer."""
    parts, dz = [], (z1 - z0) / steps
    for i in range(steps):
        d = d0 + (d1 - d0) * (i + 0.5) / steps
        parts.append(prism(cs_at(d), z0 + i * dz, z0 + (i + 1) * dz + 0.001))
    return union(parts)


# ----------------------------------------------------------------------------
# The base (hull)
# ----------------------------------------------------------------------------
def base():
    outline = hull_outline()
    inside = rrect(X_IN0, Y_IN0, X_IN1, Y_IN1, max(0.6, CORNER_R - WALL))
    solid = [prism(outline, 0.0, H)]
    # landing plinth round the bottom: 0.8 mm wider, with a stepped 45 degree chamfer
    solid.append(prism(hull_outline(0.8), 0.0, 1.6))
    solid.append(stepped(hull_outline, 1.6, 2.4, 0.8, 0.0))
    # Pi standoffs: added AFTER the inside is hollowed out (see the end), or that cut eats them
    standoffs = []
    for hx, hy in PI_HOLES:
        standoffs.append(prism(circle(hx, hy, STANDOFF_D / 2), FLOOR - 0.01, Z_PCB_BOTTOM))
        # wider foot, so the tall standoff doesn't snap off
        standoffs.append(stepped(lambda d, hx=hx, hy=hy: circle(hx, hy, STANDOFF_D / 2 + d),
                             FLOOR - 0.01, FLOOR + 2.0, 1.5, 0.0))
    # armour plate with rivets on the front wall, right of the ports
    solid.append(wall_box("front", 61.0, 85.0, Z_PCB + 3.5, H - 4.0, 0.8, 0.1))
    for u in (63.5, 82.5):
        for z in (Z_PCB + 5.5, H - 6.0):
            solid.append(cyl_along("y", u, z, 0.8, Y_OUT0 - 1.4, Y_OUT0))
    # armour plates on the back wall, either side of the vents
    solid.append(wall_box("back", -1.0, 9.5, Z_PCB - 2.0, H - 3.0, 0.8, 0.1))
    solid.append(wall_box("back", 63.0, 86.5, Z_PCB - 2.0, H - 3.0, 0.8, 0.1))
    # flat greeble ribs on the back armour (no round knob: the Pi 4B has no power button)
    for z in (Z_PCB + 2.0, Z_PCB + 6.0, Z_PCB + 10.0):
        solid.append(wall_box("back", 66.0, 84.0, z, z + 1.2, 0.8, 0.1))
    m = union(solid)

    cuts = [prism(inside, FLOOR, H + 1.0)]
    # holes for the Pi screws, through standoff and floor
    screw_holes = []
    for hx, hy in PI_HOLES:
        screw_holes.append(prism(circle(hx, hy, PI_SCREW / 2), -1.0, Z_PCB_BOTTOM + 1.0))
        screw_holes.append(cone(hx, hy, Z_PCB_BOTTOM - LEAD_IN, PI_SCREW / 2, PI_SCREW / 2 + LEAD_IN + 0.02))
        # same funnel underneath, for a bolt pushed up from below
        screw_holes.append(cone(hx, hy, -0.02, PI_SCREW / 2 + LEAD_IN + 0.02, PI_SCREW / 2, LEAD_IN + 0.02))
    # pilot holes for the lid screws in the towers
    for tx, ty in TOWERS:
        cuts.append(prism(circle(tx, ty, CASE_SCREW / 2), H - TOWER_HOLE_DEPTH, H + 1.0))
        cuts.append(cone(tx, ty, H - LEAD_IN, CASE_SCREW / 2, CASE_SCREW / 2 + LEAD_IN + 0.02))
    # port openings, each in a 0.8 mm deep bezel
    for side, _name, u0, u1, z0, z1, r in OPENINGS:
        cuts.append(wall_cut(side, u0, u1, Z_PCB + z0, Z_PCB + z1, r))
        cuts.append(wall_cut(side, u0 - 1.5, u1 + 1.5, Z_PCB + z0 - 1.5, Z_PCB + z1 + 1.5,
                             r + 1.5, inset=0.8))
    ax, az, ar = AUDIO
    _, t0, t1 = wall_span("front")
    cuts.append(cyl_along("y", ax, Z_PCB + az, ar, t0, t1))
    _, t0, t1 = wall_span("front", 0.8)
    cuts.append(cyl_along("y", ax, Z_PCB + az, ar + 1.5, t0, t1))
    # microSD: notch from the bottom up to just above the card, wider on the outside,
    # plus a notch in the floor so a finger can get at the card from below
    sy0, sy1, stop = SD_SLOT
    cuts.append(box(X_OUT0 - 2.0, X_IN0 + 1.0, sy0, sy1, -1.0, Z_PCB_BOTTOM + stop))
    cuts.append(box(X_OUT0 - 2.0, X_OUT0 + 1.2, sy0 - 3.0, sy1 + 3.0, -1.0, Z_PCB_BOTTOM + stop + 1.0))
    cuts.append(box(X_IN0 - 0.5, 6.0, sy0, sy1, -1.0, FLOOR + 1.0))
    # vents: slots in the back wall, the left wall and the front armour, in recessed frames
    vz0, vz1 = Z_PCB + 1.0, Z_PCB + 13.0
    for u in range(14, 60, 4):
        cuts.append(wall_cut("back", u - 1.0, u + 1.0, vz0, vz1, 1.0))
    cuts.append(wall_cut("back", 11.5, 60.5, vz0 - 1.5, vz1 + 1.5, 1.5, inset=0.6))
    for u in (42.0, 46.0, 50.0):
        cuts.append(wall_cut("left", u - 1.0, u + 1.0, vz0, vz1, 1.0))
    cuts.append(wall_cut("left", 39.5, 52.5, vz0 - 1.5, vz1 + 1.5, 1.5, inset=0.6))
    for u in (66.0, 70.0, 74.0, 78.0):
        cuts.append(wall_cut("front", u - 1.0, u + 1.0, Z_PCB + 5.5, H - 6.5, 1.0))
    # floor vents under the processor
    for x in range(15, 57, 4):
        cuts.append(prism(slot2d(x, 14.0, x, 44.0, 2.0), -1.0, FLOOR + 1.0))
    # keyhole slots to hang it on a wall (screw head 8 mm or less)
    if KEYHOLES:
        for kx in KEYHOLE_X:
            cuts.append(prism(circle(kx, 42.0, 4.25), -1.0, FLOOR + 1.0))
            cuts.append(prism(slot2d(kx, 42.0, kx, 50.0, 4.2), -1.0, FLOOR + 1.0))
    # panel lines: a seam round the whole hull and some vertical ones
    ring = hull_outline() - hull_outline(-0.6)
    cuts.append(prism(ring, 4.2, 5.0))
    cuts.append(prism(ring, H - 1.4, H - 0.8))
    for side, u in (("back", 62.0), ("back", 10.5), ("front", 59.0), ("left", 17.0),
                    ("right", 36.5), ("front", 3.0)):
        cuts.append(wall_cut(side, u - 0.4, u + 0.4, 5.6, H - 2.0, 0.1, inset=0.6))
    # grooves round the towers
    for tx, ty in TOWERS:
        groove = (octagon(tx, ty, TOWER_R) - octagon(tx, ty, TOWER_R - 0.6)) - rrect(
            X_OUT0 + 0.3, Y_OUT0 + 0.3, X_OUT1 - 0.3, Y_OUT1 - 0.3, CORNER_R)
        for z in (9.0, 15.0, 21.0):
            cuts.append(prism(groove, z, z + 0.8))
    return (m - union(cuts) + union(standoffs)) - union(screw_holes)


# ----------------------------------------------------------------------------
# The lid (printed top up; z = 0 is its underside)
# ----------------------------------------------------------------------------
def lid():
    fx, fy = FAN_POS
    solid = [prism(hull_outline(), 0.0, LID_T - 0.8), stepped(hull_outline, LID_T - 0.8, LID_T, 0.0, -0.8)]
    plate = union(solid)
    top = LID_T
    # panel lines in the deck
    lines = [slot2d(X_OUT0 + 2.0, 46.5, X_OUT1 - 2.0, 46.5, 0.8),
             slot2d(49.5, Y_OUT0 + 2.0, 49.5, 46.5, 0.8),
             slot2d(X_OUT0 + 2.0, 12.5, 10.0, 12.5, 0.8),
             slot2d(10.0, 12.5, 14.0, 16.5, 0.8),
             slot2d(X_OUT0 + 2.0, 40.0, 4.5, 40.0, 0.8)]
    plate = plate - prism(CrossSection.batch_boolean(lines, OpType.Add), top - 0.5, top + 1.0)

    raised = []
    # turbine intake: raised ring round the grille
    raised.append(prism(circle(fx, fy, 17.0) - circle(fx, fy, 15.0), top - 0.1, top + 1.2))
    raised.append(prism(circle(fx, fy, 4.5), top - 0.1, top + 1.6))          # the hub
    # vent bank frame
    raised.append(prism(rrect(53.5, 5.0, 84.5, 45.0, 2.0) - rrect(55.0, 6.5, 83.0, 43.5, 1.0),
                        top - 0.1, top + 0.8))
    # GPIO hatch frame
    if GPIO_HATCH:
        raised.append(prism(rrect(4.5, 47.5, 60.5, 57.0, 2.5) - rrect(5.5, 48.5, 59.5, 56.0, 1.5),
                            top - 0.1, top + 0.8))
    # tower caps
    for tx, ty in TOWERS:
        raised.append(prism(octagon(tx, ty, TOWER_R - 0.9), top - 0.1, top + 1.2))
    # the "bridge": stepped blocks at the front left
    raised.append(prism(rrect(7.0, -2.0, 23.0, 9.0, 1.0), top - 0.1, top + 0.8))
    raised.append(prism(rrect(9.0, 0.0, 21.0, 7.0, 1.0), top - 0.1, top + 1.6))
    raised.append(prism(rrect(12.0, 1.5, 18.0, 5.5, 0.8), top - 0.1, top + 2.2))
    for x in (8.5, 21.5):
        raised.append(prism(circle(x, 10.5, 1.0), top - 0.1, top + 1.4))
    # heat-sink fins next to it
    for i in range(6):
        x = 26.0 + 2.6 * i
        raised.append(prism(rrect(x, -1.5, x + 1.2, 9.0 - (i % 2) * 2.0, 0.3), top - 0.1, top + 1.0))
    # armour plate with rivets right of the GPIO hatch
    raised.append(prism(rrect(63.0, 48.5, 85.5, 56.5, 1.5), top - 0.1, top + 0.6))
    for x in (65.0, 83.5):
        for y in (50.5, 54.5):
            raised.append(prism(circle(x, y, 0.8), top - 0.1, top + 1.0))
    # strip of small greebles along the front right
    x = 52.0
    for w, h in ((4, 0.8), (2, 1.2), (6, 0.6), (3, 1.0), (5, 0.8), (2, 1.4), (4, 0.6)):
        raised.append(prism(rrect(x, -2.5, x + w, 2.5, 0.3), top - 0.1, top + h))
        x += w + 1.0
    m = plate + union(raised)

    holes = []
    for tx, ty in TOWERS:
        holes.append(prism(circle(tx, ty, CASE_SCREW_CLEAR / 2), -1.0, top + 5.0))
        holes.append(prism(circle(tx, ty, CASE_SCREW_HEAD / 2), 1.0, top + 5.0))
    # turbine grille: rings of slots split by 6 spokes
    rings = CrossSection()
    for r0, r1 in ((5.5, 7.5), (8.5, 10.5), (11.5, 13.5)):
        rings = rings + (circle(fx, fy, r1) - circle(fx, fy, r0))
    spokes = CrossSection.batch_boolean(
        [CrossSection.square((30.0, 1.6), center=True).rotate(a).translate((fx, fy)) for a in (15, 75, 135)],
        OpType.Add)
    holes.append(prism(rings - spokes, -1.0, top + 5.0))
    if FAN:
        for dx in (-FAN_HOLES / 2, FAN_HOLES / 2):
            for dy in (-FAN_HOLES / 2, FAN_HOLES / 2):
                holes.append(prism(circle(fx + dx, fy + dy, FAN_SCREW / 2), -1.0, top + 5.0))
    # vent bank
    for x in range(57, 83, 4):
        holes.append(prism(slot2d(x, 9.0, x, 40.5, 2.0), -1.0, top + 5.0))
    if GPIO_HATCH:
        holes.append(prism(rrect(6.0, 49.0, 59.0, 55.5, 1.5), -1.0, top + 5.0))
    if RIBBON_SLITS:
        holes.append(prism(rrect(45.0, 1.0, 48.0, 18.0, 1.0), -1.0, top + 5.0))   # camera (CSI)
        holes.append(prism(rrect(1.6, 18.5, 4.8, 38.0, 1.0), -1.0, top + 5.0))    # display (DSI)
    return m - union(holes)


# ----------------------------------------------------------------------------
# Add-on standoffs (printed top side down, peg up: no supports)
# ----------------------------------------------------------------------------
def retro_standoff():
    """One standoff, standing the right way up: z = 0 on the floor, peg below."""
    body = prism(circle(0, 0, RETRO_D / 2), 0.0, RETRO_H)
    # 45 degree flared foot: prints upside down without supports
    foot = cone(0, 0, 0.0, RETRO_FOOT / 2, RETRO_D / 2, (RETRO_FOOT - RETRO_D) / 2)
    peg = prism(circle(0, 0, RETRO_PEG / 2), -RETRO_PEG_L, 0.01)
    pilot = prism(circle(0, 0, RETRO_PILOT / 2), RETRO_H - RETRO_PILOT_L, RETRO_H + 1.0)
    lead = cone(0, 0, RETRO_H - 0.6, RETRO_PILOT / 2, RETRO_PILOT / 2 + 0.62)
    return union([body, foot, peg]) - union([pilot, lead])


def retro_standoffs():
    """4 of them in a row, flipped so the top (screw end) lies on the bed."""
    one = retro_standoff().rotate((180, 0, 0)).translate((0, 0, RETRO_H))
    return union([one.translate((i * 10.0, 0, 0)) for i in range(4)])


# ----------------------------------------------------------------------------
# Checks
# ----------------------------------------------------------------------------
def parts_solid(lift=0.0, sweep=0.0):
    """The Pi and its connectors where they sit in the case (optionally swept upward)."""
    out = []
    for _name, x0, x1, y0, y1, z0, z1 in PARTS:
        out.append(box(x0, x1, y0, y1, Z_PCB + z0 + lift, Z_PCB + z1 + lift + sweep))
    return union(out)


def plug_path(side, u, zc, w, h, face):
    """A plug's outline, from outside the hull to the socket face."""
    z0, z1 = Z_PCB + zc - h / 2, Z_PCB + zc + h / 2
    if side == "right":
        return box(face, X_OUT1 + 5.0, u - w / 2, u + w / 2, z0, z1)
    if side == "left":
        return box(X_OUT0 - 5.0, face, u - w / 2, u + w / 2, z0, z1)
    return box(u - w / 2, u + w / 2, Y_OUT0 - 5.0, face, z0, z1)


def check(b, l):
    ok = True
    print("Raspberry Pi 4B host case: base %.1f x %.1f x %.1f mm, with lid %.1f mm high"
          % (X_OUT1 - X_OUT0, Y_OUT1 - Y_OUT0, H, H + LID_T))

    def report(label, hit, gap):
        nonlocal ok
        good = hit < 1e-3
        ok = ok and good
        print("  %-30s %s  (room: %s)" % (label, "ok  " if good else "HITS", "%.2f mm" % gap if gap < 9 else "lots"))

    print("Board and connectors in place (must not touch the hull):")
    for name, x0, x1, y0, y1, z0, z1 in PARTS:
        part = box(x0, x1, y0, y1, Z_PCB + z0, Z_PCB + z1)
        if name == "board":       # it sits on the standoffs: check it a hair higher
            part = part.translate((0, 0, 0.01))
        report(name, (part ^ b).volume(), part.min_gap(b, 10.0))
    print("Pi rests on the standoffs (not on the floor):")
    for hx, hy in PI_HOLES:
        under = box(hx - 2.5, hx + 2.5, hy - 2.5, hy + 2.5, Z_PCB_BOTTOM - 0.3, Z_PCB_BOTTOM - 0.01)
        held = (under ^ b).volume() > 1.0
        ok = ok and held
        print("  standoff at %-22s %s" % ("(%.1f, %.1f)" % (hx, hy), "ok  " if held else "MISSING"))
    print("Board goes straight down into the base (swept from above):")
    report("whole Pi, lowered in", (parts_solid(0.01, H) ^ b).volume(), 99)
    print("Plugs slide in from outside to their socket:")
    for name, side, u, zc, w, h, face in PLUGS:
        p = plug_path(side, u, zc, w, h, face)
        report(name, (p ^ b).volume(), p.min_gap(b, 10.0))
    _, t0, _ = wall_span("front")
    ax, az, _ = AUDIO
    p = cyl_along("y", ax, Z_PCB + az, AUDIO_PLUG_R, t0 - 3.0, AUDIO_FACE)
    report("3.5 mm audio plug", (p ^ b).volume(), p.min_gap(b, 10.0))
    print("Lid on top:")
    placed = l.translate((0, 0, H))
    report("lid on the base", (placed ^ b).volume(), 99)
    if FAN:
        fx, fy = FAN_POS
        fan = box(fx - 15, fx + 15, fy - 15, fy + 15, H - 7.0, H - 0.01)
        report("30x30x7 fan under the lid", (fan ^ parts_solid()).volume(), fan.min_gap(parts_solid(), 10.0))
        report("fan vs base walls", (fan ^ b).volume(), fan.min_gap(b, 10.0))
    print("Everything fits." if ok else "SOMETHING DOES NOT FIT - see HITS above.")
    return ok


# ----------------------------------------------------------------------------
# STL out
# ----------------------------------------------------------------------------
def write_stl(path, m):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float64)[:, :3]
    t = np.asarray(mesh.tri_verts, dtype=np.int64)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("a", "<f4", 3), ("b", "<f4", 3),
                                  ("c", "<f4", 3), ("attr", "<u2")])
    rec["n"], rec["a"], rec["b"], rec["c"] = n, a, b, c
    with open(path, "wb") as f:
        f.write(b"ICT-Academie Arcade host Pi case".ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())
    print("  wrote %s (%d triangles)" % (os.path.basename(path), len(t)))


def main():
    b, l = base(), lid()
    for name, m in (("base", b), ("lid", l)):
        if m.status().name != "NoError" or m.genus() < 0:
            print("%s: mesh problem %s" % (name, m.status()))
    ok = check(b, l)
    if "--check" in sys.argv:
        return 0 if ok else 1
    here = os.path.dirname(os.path.abspath(__file__))
    write_stl(os.path.join(here, "host_case_base.stl"), b)
    write_stl(os.path.join(here, "host_case_lid.stl"), l)
    write_stl(os.path.join(here, "host_case_addon_standoffs.stl"), retro_standoffs())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
