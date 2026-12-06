"""The 3D model behind the Silvia wiring page's 3D view.

A simplified model of the inside of a Rancilio Silvia, built here from plain shapes: the case, each part roughly where it
sits, and every terminal the harness drawing and the Out of the box drawing name. The viewer (wiring-3d.js, the same
file as the Gaggia site's) mirrors the 2D drawing onto it, so the 3D view can only show the connections the 2D drawing
shows: every wire here is routed between the two terminals its run names in runs.py (or factory-data.json), starting at
the end its 2D path starts at. Run `python3 wiring_3d.py` to rebuild wiring-3d.json; it fails if a run's end has no
place in the model, and site.py fails if the model is missing anything the drawings show.

Axes, in mm: x to your right as you face the front of the machine, y up, z toward you. The origin is the middle of the
floor of the case. The case is drawn 234 mm wide, 290 mm deep and 338 mm tall, about a Silvia's own size.

Rancilio publishes exploded parts diagrams of the Silvia but no layout or wiring drawing, and the Gaggiuino docs have
none for it, so positions come from:
- Rancilio's spare parts catalogue for the Silvia M (RLCSILVIAM v.22, February 2021): its exploded views of the housing,
  the brewing group and the hydraulic system. The switch column on the left of the front panel (coffee, water, steam
  from the top: items 9, 10 and 13), the power switch (12) and the light frame (11) right of it at the top, the steam
  knob on the right; the tank at the back under the lid; the boiler upright on the group's casting, whose brew head
  reaches forward of the boiler; the 100 °C (brew, item 3) and 140 °C
  (steam, item 4) thermostats on holes along the top's front edge, brew on the left; the 165 °C safety thermostat in the
  boiler's side below the rim; the expansion valve (the OPV) off the boiler's right side at the top; the 3-way valve on
  the left of the group; the pump lying left to right, outlet on the right.
- GaggiMate's Silvia installation guide (a community project's), whose photos are of a Silvia V6 E: the boiler left of
  centre behind the front panel (element pins in a nut left of and a little behind centre, steam outlet at the rear,
  each thermostat under its own strap clamp on three screw holes along the front edge), the safety thermostat in the
  boiler's front side, the OPV's elbow on the right at the top plate, the pump under the tank shelf at the back with
  its outlet on the right, the 3-way valve at the back of the bay under the group head, and where the power switch and
  its lights sit on the front panel (right of the column, the lights about at the middle).
- Talon's build on the Gaggiuino Discord (this site's install notes): the SSR on the left wall, left of the 3-way valve;
  the PCB in its housing right of the valve (or beside the pump); mains routed high, low voltage to the PCB on the
  right; mains, the pump hose and the pump wiring through the centre at the back.

Placed for clarity, not from a photo: which spade is which on every switch, the lamp, the safety thermostat, the
element, the valve and the pump; the boiler's earth tab; the power inlet's place on the back; the SSR's height on the
wall, its and the PCB's own orientation and the sockets on the PCB's face; where the screen sits (it depends on the
mount); the Shelly's enclosure, the splices and where the loom runs. The thermocouple is drawn in the left-most clamp
hole, one of the two GaggiMate's guide suggests. The page says so.
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def r1(v):
    return round(float(v), 1)


def V(*a):
    return [r1(x) for x in a]


def add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def mul(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def lerp(a, b, t):
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def norm(a):
    d = math.sqrt(sum(x * x for x in a)) or 1.0
    return [x / d for x in a]


# ---------- shapes (materials: the names the viewer knows) ----------
def box(c, s, col, **k):
    return dict(t="box", p=V(*c), s=V(*s), c=col, **k)


def cyl(c, r, h, col, a="y", **k):
    return dict(t="cyl", p=V(*c), r=r1(r), h=r1(h), a=a, c=col, **k)


def tube(pts, r, col, **k):
    return dict(t="tube", pts=[V(*p) for p in pts], r=r1(r), c=col, **k)


def slab(foot, y, h, col, **k):
    return dict(t="slab", foot=[[r1(x), r1(z)] for x, z in foot], y=r1(y), h=r1(h), c=col, **k)


X, Y, Z = [1, 0, 0], [0, 1, 0], [0, 0, 1]
NX, NY, NZ = [-1, 0, 0], [0, -1, 0], [0, 0, -1]


def spade(c, e, col="steel", w=6.3, l=8.0):
    """a 6.3 mm tab pointing along e, centred half its length back from c"""
    ax = "x" if abs(e[0]) > .5 else "y" if abs(e[1]) > .5 else "z"
    s = {"x": (l, .9, w), "y": (w, l, .9), "z": (w, .9, l)}[ax]
    return box(add(c, mul(e, -l / 2)), s, col)


# terminals in one zone that are close together join directly (a short lead across the boiler top, a jumper between
# two switches); everything else runs through the loom
ZONE = {"boiler": "bt", "sf": "bt", "elem": "bt", "bt": "bt", "st": "bt", "tc": "bt",
        "hw": "fp", "brew": "fp", "steam": "fp", "pwr": "fp", "lamp": "fp", "pled": "fp", "nsp": "fp",
        "sol": "lo", "ssr": "lo", "psens": "", "pump": "pu", "inlet": "pu", "pcb": "", "screen": "", "shelly": "",
        "ssp": ""}


class Model:
    def __init__(self):
        self.parts, self.terms, self.nodes, self.edges = {}, {}, {}, []
        self.shell, self.areas, self.jsock, self.top = {}, {}, {}, None

    # the Silvia's own parts: shown faintly, for bearings, on a drawing that doesn't draw them
    CTX = ("inlet", "pump", "boiler", "sol", "hw", "brew", "steam", "pwr", "lamp")

    def part(self, pid, name, prims, of=None, q=None, lp=None, short=None):
        d = {"n": name, "prims": prims}
        if pid in self.CTX:
            d["ctx"] = 1
        if of:
            d["of"] = of
        if q:
            d["q"] = q
        if lp:
            d["lp"] = V(*lp)
        if short is not None:
            d["s"] = short
        self.parts[pid] = d

    def t(self, name, p, e, part, label="", nodes=(), lead=10.0, zone=None, own=None):
        if zone is None:
            zone = ZONE.get(own or part, ZONE.get(part, ""))
        self.terms[name] = {"p": list(map(float, p)), "e": e, "part": part, "l": label, "nodes": list(nodes), "lead": lead, "zone": zone, "own": own}

    def node(self, name, p):
        self.nodes[name] = list(map(float, p))

    def edge(self, a, b, side=""):
        self.edges.append((a, b, side))


# ---------- the machine ----------
XW, ZB, ZF, H = 117.0, -145.0, 145.0, 338.0


def build():
    m = Model()
    bx, bz = -42.0, 68.0          # the boiler's axis; the group's brew axis is a little in front of it
    # ----- shell: the case, walls drawn from the inside only; the rest of the machine as ghosts, for bearings
    px, py, pz = 8.0, 44.0, -96.0  # the pump
    m.shell = {
        "foot": [[-XW, ZB], [XW, ZB], [XW, ZF], [-XW, ZF]],
        "h": H,
        "ghost": [
            # the tank, at the back under its lid
            box((0, 238, -96), (178, 186, 96), "ghost"),
            # the drip tray and its grate, at the front under the group
            box((0, 22, 104), (226, 32, 84), "ghost"),
            # the group head under the boiler, its brew axis a little in front of the boiler's; the portafilter and handle
            cyl((bx, 182, bz + 24), 36, 36, "ghost2"), cyl((bx, 158, bz + 28), 33, 14, "ghost2"),
            tube([(bx, 156, bz + 60), (bx - 4, 152, bz + 114), (bx - 8, 146, bz + 174)], 7, "ghost2"),
            # the steam pipe from the boiler's top to the steam valve, the valve and its knob on the right, the wand
            tube([(bx + 12, 296, bz - 26), (bx + 14, 312, bz - 26), (60, 312, bz - 26), (88, 300, 60), (88, 262, 104)], 3, "ghost2"),
            cyl((88, 256, 112), 11, 34, "ghost2", a="z"), cyl((88, 256, 154), 18, 20, "ghost2", a="z"),
            tube([(88, 238, 120), (92, 160, 128), (96, 100, 134)], 5, "ghost2"),
            # the expansion valve (the OPV) off the boiler's right side at the top plate, and the hose from the pump up
            # to the pressure tee under it
            cyl((bx + 50, 284, bz), 6, 20, "ghost2", a="x"), cyl((bx + 64, 272, bz), 8, 26, "ghost2"),
            tube([(px + 66, py, pz), (px + 74, py + 40, pz + 30), (60, 170, 20), (bx + 76, 250, bz)], 4, "ghost2"),
            # the 3-way valve's drain, down into the drip tray
            tube([(bx - 40, 152, bz - 14), (bx - 42, 110, bz - 6), (bx - 44, 44, bz + 20)], 4, "ghost2"),
            # the tank's tube down to the pump's inlet
            tube([(-60, 160, -96), (-62, 90, -100), (px - 40, py, pz)], 4, "ghost2"),
        ],
    }
    # ----- the boiler, upright, the group bolted under it
    boiler = [cyl((bx, 204, bz), 47, 8, "boiler"), cyl((bx, 249, bz), 40, 82, "boiler"), cyl((bx, 292, bz), 41, 4, "boiler"),
              # the steam outlet's nut at the rear of the top plate
              cyl((bx + 12, 297, bz - 26), 7, 6, "brass"),
              # the earth tab on the flange
              box((bx - 50, 204, bz - 16), (6, 10, 8), "steel")]
    m.part("boiler", "Boiler", boiler, lp=(bx, 330, bz - 6), short="Boiler")
    m.t("gnd", (bx - 54, 204, bz - 16), NX, "boiler", "earth", ("LC", "LWB"), lead=9, zone="lo")
    # the element, fitted up through the boiler: its two pins come out of the top plate, left of centre
    ex, ez = bx - 12, bz - 8
    m.part("elem", "Heating element", [cyl((ex, 298, ez), 9, 6, "brass"), cyl((ex - 4, 304, ez), 1.6, 10, "steel"), cyl((ex + 4, 304, ez), 1.6, 10, "steel"),
                                        cyl((ex - 4, 300, ez), 2.6, 3, "white"), cyl((ex + 4, 300, ez), 2.6, 3, "white")],
           of="boiler", q=".elem", lp=(ex - 6, 318, ez - 6), short="Element")
    m.t("el:1", (ex - 4, 309, ez), Y, "boiler", "element 1", ("BT",), lead=8, own="elem")
    m.t("el:2", (ex + 4, 309, ez), Y, "boiler", "element 2", ("BT",), lead=8, own="elem")
    # the 165 °C safety thermostat, screwed into the boiler's front side below the top plate; its spades point up
    sy = 264.0
    m.part("sf", "Safety thermostat, 165 °C", [cyl((bx, sy, bz + 43), 7, 6, "brass", a="z"), cyl((bx, sy, bz + 53), 9, 14, "cream", a="z"),
                                                spade((bx + 5, sy + 15, bz + 53), Y), spade((bx - 5, sy + 15, bz + 53), Y)],
           of="boiler", q=".sfb", lp=(bx, sy - 17, bz + 62), short="Safety thermostat")
    m.t("sf:1", (bx + 5, sy + 15, bz + 53), Y, "boiler", "terminal 1", ("FC", "BT"), lead=7, own="sf")
    m.t("sf:2", (bx - 5, sy + 15, bz + 53), Y, "boiler", "terminal 2", ("FL", "FC", "BT"), lead=7, own="sf")
    # the brew (100 °C) and steam (140 °C) thermostats along the top plate's front edge, brew on the left as in
    # Rancilio's diagram, each under its own strap clamp on two of three screw holes (out of the box); the
    # thermocouple goes in the left-most hole, which the brew thermostat's clamp used
    HOLE = {"A": (bx - 26, bz + 22), "B": (bx, bz + 34), "C": (bx + 26, bz + 22)}
    for pid, nm, h0, h1 in (("bt", "Brew thermostat, 100 °C", "A", "B"), ("st", "Steam thermostat, 140 °C", "B", "C")):
        (ax, az), (cx, cz) = HOLE[h0], HOLE[h1]
        tx, tz = (ax + cx) / 2, (az + cz) / 2 - 2
        m.part(pid, nm, [cyl((tx, 299, tz), 8, 9, "dark"),
                         tube([(ax, 295.5, az), (tx, 304.5, tz), (cx, 295.5, cz)], 1.2, "steel"),
                         cyl((ax, 296, az), 2.6, 3, "steel"), cyl((cx, 296, cz), 2.6, 3, "steel"),
                         spade((tx - 4, 312, tz), Y), spade((tx + 4, 312, tz), Y)],
               lp=(tx, 322, tz + 4), short=nm.split(",")[0])
        m.t(pid + ":a", (tx - 4, 312, tz), Y, pid, "", ("BT",), lead=7)
        m.t(pid + ":b", (tx + 4, 312, tz), Y, pid, "", ("BT",), lead=7)
    hx, hz = HOLE["A"]
    m.part("tc", "Thermocouple", [cyl((hx, 298, hz), 3.2, 8, "steel"), cyl((hx, 304, hz), 1.8, 6, "copper")],
           of="boiler", lp=(hx - 4, 318, hz + 4), short="Thermocouple")
    m.t("tc", (hx, 307, hz), Y, "tc", "", ("BT",), lead=8)
    # ----- the 3-way valve, hanging under the left side of the group's casting, at the back of the bay under the
    # group; its spades on its front, for clarity
    vx, vy, vz = bx - 40, 176.0, bz - 14
    m.part("sol", "3-way solenoid valve", [box((vx, vy, vz), (22, 30, 24), "black"), cyl((vx, vy - 20, vz), 7, 10, "brass"),
                                           spade((vx, vy + 9, vz + 12), Z), spade((vx - 6, vy - 5, vz + 12), Z), spade((vx + 6, vy - 5, vz + 12), Z)],
           lp=(vx - 6, vy + 24, vz + 4), short="3-way valve")
    m.t("sol:gnd", (vx, vy + 9, vz + 12), Z, "sol", "earth", ("SOL",), lead=8)
    m.t("sol:N", (vx - 6, vy - 5, vz + 12), Z, "sol", "N", ("SOL",), lead=8)
    m.t("sol:coil", (vx + 6, vy - 5, vz + 12), Z, "sol", "coil", ("SOL",), lead=8)
    # ----- the pump, lying left to right at the back under the tank, outlet on the right; its 110 °C fuse on the coil
    m.part("pump", "Pump and its thermal fuse", [box((px, py, pz), (44, 46, 50), "black"), cyl((px + 40, py, pz), 12, 40, "cream", a="x"),
                                                 cyl((px + 64, py, pz), 6, 10, "brass", a="x"), cyl((px - 30, py, pz), 6, 16, "cream", a="x"),
                                                 cyl((px - 9, py + 26, pz + 14), 3.4, 12, "blue", a="z"),
                                                 spade((px - 9, py + 29, pz + 4), Y), spade((px + 9, py + 29, pz + 4), Y)],
           lp=(px, py + 46, pz), short="Pump")
    m.t("pump:N", (px - 9, py + 29, pz + 4), Y, "pump", "fuse", ("PU",), lead=8)
    m.t("pump:L", (px + 9, py + 29, pz + 4), Y, "pump", "coil", ("PU",), lead=8)
    # ----- the power inlet: on the back, low (its place on the back panel varies, so this one is for clarity)
    ix, iy, iz = 60.0, 44.0, ZB + 8
    m.part("inlet", "Power inlet", [box((ix, iy, iz), (34, 26, 16), "black"),
                                    spade((ix - 9, iy - 5, iz + 12), Z), spade((ix, iy + 6, iz + 12), Z), spade((ix + 9, iy - 5, iz + 12), Z)],
           lp=(ix, iy + 22, iz + 6), short="Power inlet")
    m.t("inlet:L", (ix - 9, iy - 5, iz + 12), Z, "inlet", "L", ("IN",), lead=8)
    m.t("inlet:E", (ix, iy + 6, iz + 12), Z, "inlet", "earth", ("IN",), lead=8)
    m.t("inlet:N", (ix + 9, iy - 5, iz + 12), Z, "inlet", "N", ("IN",), lead=8)
    # ----- the front panel: the switch column on the left (brew, hot water, steam from the top), the power switch
    # right of it, the lights beside that. Each switch's spades are seen from the back, the pole on the drawing's left
    # on your left as you look at them from behind (+x), the drawing's top row (the centre spades) above.
    SZ = 128.0     # the switch bodies' middle
    TIP = 111.0    # their spades' tips, pointing back into the case
    def switch(pid, nm, x0, y0, short):
        pr = [box((x0, y0, SZ), (26, 24, 30), "black"), box((x0, y0, ZF + 2), (22, 20, 4), "dark")]
        for pole, dx in (("A", 6), ("B", -6)):
            for row, dy in (("c", 5), ("o", -5)):
                pr.append(spade((x0 + dx, y0 + dy, TIP), NZ))
        m.part(pid, nm, pr, lp=(x0, y0 + 20, SZ - 6), short=short)
    for pid, nm, y0 in (("brew", "Brew switch", 306.0), ("hw", "Hot water switch", 276.0), ("steam", "Steam switch", 246.0)):
        switch(pid, nm, -74.0, y0, nm)
        # the drawing's left pole is the one the harness uses (signal on its centre spade, ground on its outer); out of
        # the box it is the neutral pole, and the right one the line pole. No names on these spades: the harness
        # drawing's top row is the centre spades, but out of the box which spade is which isn't known
        m.t(pid + ":Nin", (-68, y0 + 5, TIP), NZ, pid, "", ("FL",), lead=4)
        m.t(pid + ":Nout", (-68, y0 - 5, TIP), NZ, pid, "", ("FL",), lead=4)
        m.t(pid + ":Lin", (-80, y0 + 5, TIP), NZ, pid, "", ("FL",), lead=4)
        m.t(pid + ":Lout", (-80, y0 - 5, TIP), NZ, pid, "", ("FL",), lead=4)
    switch("pwr", "Power switch", -15.0, 306.0, "Power switch")
    # the outer spades sit right over the steam thermostat, so their wires turn off short; the centre ones have room
    m.t("pwr:Lout", (-9, 311, TIP), NZ, "pwr", "L centre", ("FC", "FL"), lead=7)
    m.t("pwr:Lin", (-9, 301, TIP), NZ, "pwr", "L outer", ("FC", "FL"), lead=4)
    m.t("pwr:Nout", (-21, 311, TIP), NZ, "pwr", "N centre", ("FC", "FL"), lead=7)
    m.t("pwr:Nin", (-21, 301, TIP), NZ, "pwr", "N outer", ("FC", "FL"), lead=4)
    lx, ly = 8.0, 298.0
    m.part("lamp", "Heating lamp", [cyl((lx, ly, ZF - 4), 5, 12, "orange", a="z"), cyl((lx, ly, ZF - 16), 4, 12, "dark", a="z"),
                                    spade((lx, ly + 5, 124), NZ), spade((lx, ly - 5, 124), NZ)],
           lp=(lx + 4, ly - 14, ZF - 8), short="Heating lamp")
    m.t("lamp:L", (lx, ly + 5, 124), NZ, "lamp", "L", ("FC",), lead=8)
    m.t("lamp:N", (lx, ly - 5, 124), NZ, "lamp", "N", ("FC",), lead=8)
    # ----- the install: the SSR on the left wall, left of the 3-way valve and a little below it; the PCB in its
    # housing on the right
    rx, ry, rz = -XW + 11.5, 130.0, bz - 8
    fx = rx + 11.6     # the SSR's face, toward the middle
    SCR = {"ssr:2": (ry + 12, rz + 20), "ssr:1": (ry - 12, rz + 20), "ssr:+": (ry + 12, rz - 20), "ssr:-": (ry - 12, rz - 20)}
    m.part("ssr", "Solid-state relay (SSR)", [box((rx, ry, rz), (23, 44, 60), "white"), box((fx, ry, rz), (1, 34, 30), "blue")] +
           [cyl((fx + .6, y, z), 4, 3, "steel", a="x") for y, z in SCR.values()],
           lp=(fx + 4, ry + 32, rz), short="SSR")
    for nm, (y, z) in SCR.items():
        lab = {"ssr:1": "load 1", "ssr:2": "load 2", "ssr:+": "+", "ssr:-": "−"}[nm]
        m.t(nm, (fx + 2, y, z), X, "ssr", lab, ("LWB",) if nm in ("ssr:1", "ssr:2") else ("LWB", "LC"), lead=10)
    qx, qy, qz = XW - 14, 112.0, 26.0
    face = qx - 11.5   # the board's face, toward the middle
    pcb = [box((qx, qy, qz), (22, 64, 84), "black"), box((face + .4, qy, qz), (1.2, 56, 76), "pcb")]
    # socket: (along the face toward the front, up, pins, step along, step up); the mains spades at the back edge
    SOCK = {"J13": (-34, 20, ["3"], 0, 0), "J12": (-34, 9, ["P"], 0, 0), "J11": (-34, -2, ["L"], 0, 0), "J10": (-34, -13, ["N"], 0, 0),
            "J6": (-14, 22, ["5V", "GND", "P"], 4, 0), "J4": (12, 22, ["−", "+"], 5, 0),
            "J7": (31, 14, ["GND", "S", "B"], 0, -4), "J5": (31, -4, ["GND", "B15", "A12"], 0, -4),
            "J1": (-14, -22, ["GND", "TX", "RX", "5V"], 4, 0), "J9": (12, -22, ["GND", "R1", "R2"], 4, 0),
            "J8": (-14, -8, ["D2", "5V", "GND", "CLK", "D1"], 3, 0), "J2": (14, -10, ["CLK", "DATA", "3V3", "GND"], 3, 0)}
    for J, (u, v, pins, du, dv) in SOCK.items():
        n = len(pins)
        mains = J in ("J10", "J11", "J12", "J13")
        cu, cv = u + du * (n - 1) / 2, v + dv * (n - 1) / 2
        if mains:
            pcb.append(dict(spade((face - 8, qy + v, qz + u), NX), j=J))
        else:
            w, h = (abs(du) * (n - 1) + 6, 6) if du else (6, abs(dv) * (n - 1) + 6)
            pcb.append(box((face - 2.5, qy + cv, qz + cu), (5, h, w), "cream", j=J))
        m.jsock[J] = V(face - (9 if mains else 6), qy + cv, qz + cu)
        if J == "J2":
            # the optional ToFnLED's Qwiic cable, one plug (the socket is on the back of the board)
            m.t("J2", (face - 5, qy + cv, qz + cu), NX, "pcb", "J2, on the back", ("LR",), lead=8)
        if J in ("J8", "J2"):
            continue   # the scales and ToF sockets: optional, not wired on this drawing, so no pin names
        for i, pn in enumerate(pins):
            m.t(f"{J}:{pn}", (face - (8 if mains else 5), qy + v + dv * i, qz + u + du * i), NX, "pcb", f"{J} {pn}", ("LR",), lead=10 if mains else 8)
        if J in ("J1", "J4", "J6"):
            # the sensor and screen cables end in one plug on the socket's middle
            m.t(J, (face - 5, qy + cv, qz + cu), NX, "pcb", "", ("LR",), lead=8)
    m.part("pcb", "Gaggiuino PCB", pcb, lp=(face - 4, qy + 42, qz), short="PCB")
    # ----- the pressure sensor, hanging below its tee under the expansion valve, at the boiler's right side
    sx, sz = bx + 64, bz
    m.part("psens", "Pressure sensor and tee", [cyl((sx, 250, sz), 6, 14, "brass"), cyl((sx, 228, sz), 10, 26, "steel"), cyl((sx, 210, sz), 6, 10, "black")],
           lp=(sx + 16, 236, sz), short="Pressure sensor")
    m.t("psens", (sx, 205, sz), NY, "psens", "", ("PSN",), lead=8)
    # ----- the optional ToFnLED, under the tank lid at the back right; its cable comes up the right wall
    tfp = (64.0, 326.0, -80.0)
    m.part("tof", "ToFnLED (optional)", [box(tfp, (30, 6, 22), "black")], lp=(tfp[0], tfp[1] + 12, tfp[2]), short="ToFnLED")
    m.t("tof", (tfp[0] + 15, tfp[1], tfp[2]), X, "tof", "", ("TKR",), lead=8)
    # ----- the screen, on the top at the front (where it sits depends on the mount); its cable goes in at the top
    m.part("screen", "4.3 in screen", [box((40, 375, 132), (112, 72, 14), "black"), box((40, 375, 139.4), (96, 58, .8), "screen")],
           lp=(40, 422, 132), short="Screen")
    m.t("scr", (78, 339, 126), NY, "screen", "", ("SC",), lead=10)
    # ----- with the Shelly: the Shelly in an enclosure outside the back, the neutral splice by the power switch, the
    # 5 V power light where the stock one was, on two splices in the screen cable
    ex2, ey2, ez2 = 18.0, 92.0, ZB - 30
    m.part("encl", "Shelly enclosure", [box((ex2, ey2, ez2), (76, 64, 50), "glassbox")], of="shelly", q=".box", lp=(ex2, ey2 + 40, ez2), short="Shelly enclosure")
    m.part("shelly", "Shelly smart relay", [box((ex2, ey2 + 8, ez2 + 4), (42, 18, 36), "blue")], lp=(ex2, ey2 + 26, ez2 + 4), short="Shelly")
    for i, nm in enumerate(("O", "SW", "L", "N")):
        m.t(f"sh:{nm}", (ex2 - 15 + i * 10, ey2 + 8, ez2 + 23), Z, "shelly", nm, ("EN",), lead=5)
    m.part("nsp", "BN2 neutral splice", [cyl((-15, 282, 110), 3, 16, "blue", a="x")], lp=(-15, 272, 110), short="BN2 splice")
    m.t("nsp:a", (-23, 282, 110), NX, "nsp", "", ("FC", "FL"), lead=6)
    m.t("nsp:b", (-7, 282, 110), X, "nsp", "", ("FC", "FL"), lead=6)
    m.part("pled", "Power LED (5 V)", [cyl((lx, 314, ZF - 4), 4, 12, "green", a="z"), cyl((lx, 314, ZF - 16), 3.5, 12, "dark", a="z")],
           lp=(lx + 4, 330, ZF - 8), short="Power LED")
    m.t("pled:+", (lx + 3, 314, 124), NZ, "pled", "+", ("FC",), lead=8)
    m.t("pled:-", (lx - 3, 314, 124), NZ, "pled", "−", ("FC",), lead=8)
    m.part("ssp", "Splices in the screen cable", [cyl((100, 300, 112), 2.4, 12, "cream"), cyl((100, 284, 112), 2.4, 12, "cream")],
           of="pled", q=".splice", lp=(100, 314, 112), short="Splices")
    m.t("s5v", (100, 306, 112), Y, "pled", "5V", ("RWT",), lead=6, own="ssp")
    m.t("sgnd", (100, 278, 112), NY, "pled", "GND", ("RWT",), lead=6, own="ssp")
    # ----- the loom: mains up the left wall and across the front top, low voltage up the right wall to the PCB, the
    # pump's wiring and the inlet's through the middle at the back
    n = m.node
    # the front run goes over the boiler's top, not across its front: the switches sit only a few mm in front of it,
    # and only silicone wire rated to 200 °C may touch it (official Finishing Touches). Their wires climb the gap
    # between the switches and the boiler's curve to it
    n("FL", (-78, 324, 108)); n("FC", (-6, 326, 110)); n("FR", (40, 322, 104))
    n("BT", (bx - 8, 322, bz - 30))
    n("LWT", (-104, 262, 26)); n("LWB", (-104, 150, 26))
    n("SOL", (vx - 6, 150, vz + 18))
    n("LC", (-36, 128, 14)); n("LR", (66, 126, 24))
    n("RWT", (104, 290, 92)); n("RWB", (104, 168, 40))
    n("RS", (0, 116, -36)); n("PU", (px, 88, pz + 6)); n("IN", (ix, 76, ZB + 30)); n("EN", (ex2, ey2 + 8, ZB + 12))
    n("PSN", (sx + 10, 190, sz - 8)); n("SC", (88, 330, 112)); n("TKR", (100, 310, -60))
    e = m.edge
    e("FL", "FC"); e("FC", "FR")
    e("FL", "LWT", "L"); e("LWT", "LWB", "L"); e("LWB", "LC", "L"); e("BT", "LWT", "L"); e("BT", "FL"); e("BT", "FC")
    e("LWB", "SOL"); e("SOL", "LC")
    e("LC", "LR"); e("LC", "RS"); e("LR", "RS"); e("RS", "PU"); e("RS", "IN"); e("PU", "IN"); e("IN", "EN"); e("RS", "EN")
    e("LR", "RWB", "R"); e("RWB", "RWT", "R"); e("RWT", "FR", "R"); e("RWT", "SC"); e("SC", "FR")
    e("PSN", "LR"); e("PSN", "LC"); e("PSN", "RWB")
    e("BT", "RWT", "R"); e("RWB", "TKR", "R")
    # ----- only the install film shows these (Show the change in 3D): the top cover and cup tray, the power cord with its
    # plug and a wall outlet. The runbook says to take off the cup tray, the top cover and whatever panels you need; the
    # cover is drawn as one plate over the case, and its fixings aren't drawn (no source here shows them). Sizes and the
    # cord's run are this site's, for bearings only
    m.part("x:cover", "Top cover", [slab(m.shell["foot"], H, 1.6, "steel")], lp=(0, H + 14, 20), short="Top cover")
    m.part("x:cupt", "Cup tray", [box((0, H + 3.4, 0), (2 * XW - 16, 2, 2 * ZF - 24), "dark")], lp=(0, H + 16, -30), short="Cup tray")
    m.part("x:tank", "Water tank", [box((0, 238, -96), (176, 184, 94), "water")], lp=(0, 300, -96), short="Water tank")
    m.part("x:tray", "Drip tray", [box((0, 22, 104), (224, 30, 82), "dark"), box((0, 38, 104), (220, 2, 78), "steel")], lp=(0, 50, 120), short="Drip tray")
    z0 = iz - 9
    m.part("x:cord", "Power cord", [box((ix, iy, z0 - 17), (28, 20, 34), "cord"),
                                    tube([(ix, iy, z0 - 34), (ix, iy - 6, z0 - 52), (ix + 4, iy - 30, z0 - 60), (ix + 8, 4, z0 - 70),
                                          (ix + 20, 2, z0 - 120), (ix + 34, 8, z0 - 170), (ix + 40, 30, z0 - 196), (ix + 44, 40, z0 - 205)], 3.2, "cord")],
           lp=(ix + 20, 40, z0 - 80), short="Power cord")
    m.part("x:plug", "Plug", [box((ix + 44, 44, z0 - 210), (22, 30, 14), "cord"), box((ix + 39, 50, z0 - 218.5), (1, 9, 3), "steel"), box((ix + 49, 50, z0 - 218.5), (1, 9, 3), "steel")],
           lp=(ix + 44, 66, z0 - 210))
    m.parts["x:plug"]["s"] = ""
    m.part("x:wall", "Wall outlet", [box((ix + 44, 44, z0 - 222), (72, 116, 4), "white"), box((ix + 44, 44, z0 - 219.6), (40, 64, 1.2), "cream")], lp=(ix + 44, 114, z0 - 222))
    m.parts["x:wall"]["s"] = ""
    m.film = {
        # the thermocouple screws into the left-most clamp hole; the thermostats lift off once their clamps are undone
        "ax": {"tc": {"p": V(hx, 296, hz), "e": Y}},
        "lift": {"bt": V(0, 1, 0), "st": V(0, 1, 0)},
        "shots": {"cord": {"c": V(ix + 18, 40, z0 - 100), "r": 190, "dir": V(-.8, .35, -.5)},
                  "top": {"c": V(0, H - 20, 0), "r": 170, "dir": V(-.3, .85, .45)},
                  "low": {"c": V(0, 150, 0), "r": 290, "dir": V(-.6, .4, .7)}},
        "with_cover": ["x:cupt"],
    }
    # ----- camera spots
    m.areas = {
        "whole": {"n": "Whole machine", "c": V(0, 176, 0), "r": 232, "dir": V(-.55, .55, .8)},
        "sw": {"n": "Switches", "c": V(-40, 282, 112), "r": 92, "dir": V(-.5, .7, -.5)},
        "boiler": {"n": "Boiler", "c": V(bx, 286, bz + 6), "r": 88, "dir": V(-.3, .9, .35)},
        "lower": {"n": "Valve, SSR and PCB", "c": V(-10, 150, 40), "r": 132, "dir": V(-.3, .35, .89)},
        "pump": {"n": "Pump and inlet", "c": V(28, 60, -104), "r": 92, "dir": V(.5, .75, .45)},
    }
    m.top = {"c": V(0, 200, 0), "r": 210}
    return m


# ---------- which terminal each end of each run lands on ----------
# (the wording of runs.py's frm and to; the first rule that matches wins)
END_RULES = [
    (r"^Power inlet, L", "inlet:L"), (r"^Power inlet, N", "inlet:N"), (r"^Power inlet, earth", "inlet:E"),
    (r"^Power switch, L pole outer", "pwr:Lin"), (r"^Power switch, L pole center", "pwr:Lout"),
    (r"^Power switch, N pole outer", "pwr:Nin"), (r"^Power switch, N pole center", "pwr:Nout"),
    (r"^SSR load terminal 1", "ssr:1"), (r"^SSR load terminal 2", "ssr:2"), (r"^SSR control \+", "ssr:+"), (r"^SSR control −", "ssr:-"),
    (r"^Safety thermostat.*terminal 1", "sf:1"), (r"^Safety thermostat.*terminal 2", "sf:2"),
    (r"^Boiler element, terminal 1", "el:1"), (r"^Boiler element, terminal 2", "el:2"), (r"^Boiler ground", "gnd"),
    (r"^Heating lamp, L", "lamp:L"), (r"^Heating lamp, N", "lamp:N"),
    (r"^Pump, thermal-fuse", "pump:N"), (r"^Pump, coil", "pump:L"),
    (r"^Solenoid, N", "sol:N"), (r"^Solenoid, coil", "sol:coil"), (r"^Solenoid ground", "sol:gnd"),
    (r"^PCB J10", "J10:N"), (r"^PCB J11", "J11:L"), (r"^PCB J12", "J12:P"), (r"^PCB J13", "J13:3"),
    (r"^PCB J7 GND", "J7:GND"), (r"^PCB J7 S", "J7:S"), (r"^PCB J7 B", "J7:B"), (r"^PCB J5 B15", "J5:B15"),
    (r"^PCB J2", "J2"), (r"^ToF sensor", "tof"), (r"^PCB J9 R1", "J9:R1"), (r"^PCB J9 GND", "J9:GND"), (r"^PCB J6", "J6"), (r"^PCB J4", "J4"), (r"^PCB J1\b", "J1"),
    (r"^Pressure transducer", "psens"), (r"^Thermocouple", "tc"), (r"^4\.3 in Gen 3\.5 screen", "scr"),
    (r"^(Steam|Brew|Hot water) switch, ground pole center", "{sw}:Nin"), (r"^(Steam|Brew|Hot water) switch, ground pole outer", "{sw}:Nout"),
    (r"^Shelly, ([A-Z]+) terminal", "sh:{1}"), (r"^BN2 neutral splice", "nsp:{side}"),
    (r"^Power LED, \+", "pled:+"), (r"^Power LED, −", "pled:-"),
    (r"^4\.3 in screen cable, 5V", "s5v"), (r"^4\.3 in screen cable, GND", "sgnd"),
]
SW = {"Steam": "steam", "Brew": "brew", "Hot water": "hw"}


def term_of(text, side):
    for pat, t in END_RULES:
        mm = re.match(pat, text)
        if mm:
            if "{sw}" in t:
                t = t.replace("{sw}", SW[mm.group(1)])
            if "{1}" in t:
                t = t.replace("{1}", mm.group(1))
            if "{side}" in t:
                # AC2 ends on one side of the splice, AC8 and AC9 start on the other
                t = t.replace("{side}", "a" if side == "to" else "b")
            return t
    raise SystemExit(f"3D model: no terminal for {text!r}")


# where each terminal sits on the 2D harness drawing (wiring_svg.py), to tell which end a run's path starts at
HARN2D = {
    "inlet:L": (656, 790), "inlet:E": (720, 790), "inlet:N": (786, 790),
    "pwr:Lout": (693, 75), "pwr:Lin": (693, 115), "pwr:Nout": (747, 75), "pwr:Nin": (747, 115),
    "lamp:L": (560, 75), "lamp:N": (560, 115),
    "ssr:+": (190, 316), "ssr:-": (290, 316), "ssr:2": (190, 424), "ssr:1": (290, 424),
    "sf:1": (127, 564), "sf:2": (95, 564), "el:1": (132, 700), "el:2": (248, 700), "gnd": (297, 610), "tc": (215, 592),
    "sol:gnd": (420, 560), "sol:N": (400, 640), "sol:coil": (440, 640), "pump:N": (524, 560), "pump:L": (580, 560),
    "psens": (845, 560), "scr": (1040, 172),
    "J1": (1040, 232), "J7:GND": (930, 262), "J7:S": (930, 280), "J7:B": (930, 298), "J5:B15": (930, 348),
    "J9:GND": (930, 398), "J9:R1": (930, 416), "J6": (930, 484), "J4": (930, 543),
    "J13:3": (930, 730), "J12:P": (930, 752), "J11:L": (930, 774), "J10:N": (930, 796),
    "sh:O": (680, 360), "sh:SW": (720, 330), "sh:L": (700, 420), "sh:N": (750, 420),
    "J2": (1194, 597), "tof": (1220, 560), "nsp:a": (786, 166), "nsp:b": (786, 134), "pled:+": (946, 68), "pled:-": (946, 152), "s5v": (1070, 202), "sgnd": (1010, 202),
}
for _p, _x in (("hw", 100), ("brew", 260), ("steam", 420)):
    HARN2D.update({_p + ":Nin": (_x - 27, 75), _p + ":Nout": (_x - 27, 115), _p + ":Lin": (_x + 27, 75), _p + ":Lout": (_x + 27, 115)})


def path_start(d):
    if not isinstance(d, str):
        d = d[0]
    mm = re.match(r"M\s*([-\d.]+)[ ,]([-\d.]+)", d)
    return float(mm.group(1)), float(mm.group(2))


def first_end(start, a, b, pos, what):
    """which of a run's two terminals its 2D path starts at"""
    da = math.hypot(start[0] - pos[a][0], start[1] - pos[a][1])
    db = math.hypot(start[0] - pos[b][0], start[1] - pos[b][1])
    near, dd = (a, da) if da <= db else (b, db)
    assert dd < 45, f"{what}: its 2D path starts at {start}, far from both its ends ({a} {da:.0f} px, {b} {db:.0f} px)"
    return (a, b) if near == a else (b, a)


# ---------- routing (the Gaggia site's, unchanged) ----------
def offsets(i):
    col, row = i % 7, (i // 7) % 7
    dep = (col + 2 * row) % 7
    s = 2.7
    return [(col - 3) * s, (row - 1.5) * s, (dep - 3) * s]


def shortest(m, a, b, lv):
    import heapq
    adj = {}
    for x, y, side in m.edges:
        w = dist(m.nodes[x], m.nodes[y]) * (2.6 if (side == "L" and lv) or (side == "R" and not lv) else 1.0)
        adj.setdefault(x, []).append((y, w))
        adj.setdefault(y, []).append((x, w))
    best, prev, pq = {a: 0.0}, {}, [(0.0, a)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == b:
            break
        if d > best.get(u, 1e18):
            continue
        for v, w in adj.get(u, []):
            nd = d + w
            if nd < best.get(v, 1e18):
                best[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    if b not in best:
        return None, 1e18
    path = [b]
    while path[-1] != a:
        path.append(prev[path[-1]])
    return path[::-1], best[b]


def route(m, ta, tb, lv, idx):
    A, B = m.terms[ta], m.terms[tb]
    pa, pb = A["p"], B["p"]
    ea, eb = add(pa, mul(norm(A["e"]), A["lead"])), add(pb, mul(norm(B["e"]), B["lead"]))
    d = dist(pa, pb)
    shared = (A["zone"] and A["zone"] == B["zone"]) or (set(A["nodes"]) & set(B["nodes"]) and d < 60)
    if d < 26:
        mid = add(lerp(ea, eb, .5), mul(norm(add(norm(A["e"]), norm(B["e"]))), 5))
        return [pa, ea, mid, eb, pb]
    if d < 112 and shared and A["e"][2] < -.9 and B["e"][2] < -.9 and pa[2] > 100 and pb[2] > 100:
        # a jumper between two spades on the front panel keeps close behind the panel, clear of the boiler
        mid = lerp(ea, eb, .5)
        # step 6 mm outboard (away from the boiler) so it passes beside, not through, the spades it skips
        mid = [mid[0] - 6.0, mid[1], 112.0]
        return [pa, ea, mid, eb, pb]
    if d < 112 and shared:
        up = norm(add(add(norm(A["e"]), norm(B["e"])), [0, .6, 0]))
        o = offsets(idx)
        mid = add(add(lerp(ea, eb, .5), mul(up, min(16.0, 4 + d * .14))), mul(o, .5))
        return [pa, ea, mid, eb, pb]
    best = None
    for na in A["nodes"]:
        for nb in B["nodes"]:
            path, cost = shortest(m, na, nb, lv)
            if path is None:
                continue
            cost += dist(ea, m.nodes[na]) + dist(eb, m.nodes[nb])
            if best is None or cost < best[0]:
                best = (cost, path)
    if best is None:
        raise SystemExit(f"no route {ta} -> {tb}")
    o = offsets(idx)
    pts = [pa, ea]
    for nd in best[1]:
        q = add(m.nodes[nd], o)
        if dist(q, pts[-1]) > 9:
            pts.append(q)
    if dist(eb, pts[-1]) < 6:
        pts.pop()
    pts += [eb, pb]
    return pts


def wires_for(m, jobs):
    """jobs: (id, terminal a, terminal b, low voltage?, extra) -> {id: {p, a, b, ...}}, each wire with its own place
    in the bundles, mains first"""
    out = {}
    order = sorted(range(len(jobs)), key=lambda i: (jobs[i][3], i))
    for k, i in enumerate(order):
        wid, a, b, lv, extra = jobs[i]
        for t in (a, b):
            if t not in m.terms:
                raise SystemExit(f"3D model: no place for terminal {t!r} (wire {wid})")
        o = {"p": [V(*p) for p in route(m, a, b, lv, k)], "a": a, "b": b}
        o.update(extra)
        out[wid] = o
    return out


def lib_of(m):
    terms = {k: dict({"p": V(*t["p"]), "e": [round(x, 2) for x in norm(t["e"])], "part": t["part"], "l": t["l"]}, **({"o": t["own"]} if t.get("own") else {}))
             for k, t in m.terms.items()}
    out = {"shell": m.shell, "parts": m.parts, "terms": terms, "areas": m.areas, "jsock": m.jsock, "jdir": [-1, 0, 0], "top": m.top}
    if getattr(m, "film", None):
        out["film"] = m.film
    return out


SYS_R = {"L": 1.45, "H": 1.45, "N": 1.45, "E": 1.35, "LV": 1.0, "LVG": 1.0, "S": 1.2, "LMP": 1.1, "STK": 1.0, "OPT": 1.0}
LVS_ = ("LV", "LVG", "S", "OPT")
BOILER = ("boiler", "elem", "sf", "tc", "bt", "st")


def settle(m, wires):
    """relax3d.relax over one drawing's wires (as on the Gaggia site): wires pushed apart and out of the parts they
    don't land on, inside the walls, and low voltage kept 8 mm clear of the boiler and what's fitted to it ("Check that
    nothing (other than silicone-jacketed wires rated to 200C) can touch the boiler", official Finishing Touches); a
    wire may touch the parts it lands on near its ends"""
    import math
    import relax3d
    parts = m.parts
    used = {"boiler", "pump", "sol", "inlet"}
    for w in wires.values():
        for t in (w["a"], w["b"]):
            T = m.terms[t]
            used.add(T["part"])
            if T.get("own"):
                used.add(T["own"])
    for pid, d in list(parts.items()):
        if d.get("of") in used and not d.get("q"):
            used.add(pid)
    used |= {pid for pid in ("elem", "sf", "bt", "st") if pid in parts}
    solids = {pid: relax3d.shape_fns(parts[pid]["prims"]) for pid in used if pid in parts and parts[pid].get("prims")}

    def own(wid, end):
        T = m.terms[wires[wid]["a" if end == 0 else "b"]]
        s = {T["part"]}
        if T.get("own"):
            s.add(T["own"])
        for pid in list(s):
            if parts.get(pid, {}).get("of"):
                s.add(parts[pid]["of"])
        s |= {pid for pid, d in parts.items() if d.get("of") in s}
        return s

    def radius(wid):
        return SYS_R.get(wires[wid].get("sys"), 1.3)

    def gap(wid, pid):
        if pid in BOILER:
            return 8.0 if wires[wid].get("sys") in LVS_ else 1.2
        return relax3d.PART_GAP

    f = m.shell["foot"]
    walls = []
    for i in range(len(f)):
        (x0, z0), (x1, z1) = f[i], f[(i + 1) % len(f)]
        nx, nz = z1 - z0, -(x1 - x0)
        L = math.hypot(nx, nz)
        nx, nz = nx / L, nz / L
        if nx * -x0 + nz * -z0 < 0:
            nx, nz = -nx, -nz
        walls.append(((x0, z0), (x1, z1), (nx, nz)))

    def inside(p):
        return all((p[0] - a[0]) * n[0] + (p[2] - a[1]) * n[1] > -0.5 for a, b, n in walls)

    keep_in = {wid for wid, w in wires.items() if inside(m.terms[w["a"]]["p"]) and inside(m.terms[w["b"]]["p"])}
    relax3d.relax(wires, radius, solids, own, walls=walls, keep_in=keep_in, gap=gap)


def main():
    import fac_silvia as FS
    import wiring_svg as WS
    from runs import runs_for
    m = build()
    out = {"v": 1, "lib": {"S": lib_of(m)}, "variants": {}, "fac": {}}
    LVS = ("LV", "LVG", "S", "OPT")
    for key, sh in (("h", False), ("h-sh", True)):
        paths = WS.PATHS_SH if sh else WS.PATHS
        jobs = []
        for r in runs_for(sh):
            if r["id"] not in paths:
                continue   # optional runs aren't drawn
            a, b = term_of(r["frm"], "frm"), term_of(r["to"], "to")
            a, b = first_end(path_start(paths[r["id"]]), a, b, HARN2D, f"{key} {r['id']}")
            jobs.append((r["id"], a, b, r["sys"] in LVS, {"lab": [r["id"], r["id"]], "sys": r["sys"]}))
        T = wires_for(m, jobs)
        settle(m, T)
        out["variants"][key] = {"lib": "S", "fac": "F", "wires": T, "stk": {}}
        print(key, len(T), "wires")
    # Out of the box: the stock circuit's own terminal names; each wire starts where its path on the factory drawing does
    fm = FS.factory_map()
    fb = FS.build()
    pos = {t: (v[0], v[1]) for t, v in fm.term.items()}
    starts = {mm.group(1): path_start(mm.group(2)) for mm in re.finditer(r'data-run="(F\d+)"[^>]*><path d="([^"]+)"', fb["svg"])}
    fj = []
    for fid, r in fb["runs"].items():
        a, b = r["n"]
        a, b = first_end(starts[fid], a, b, pos, f"factory {fid}")
        fj.append((fid, a, b, False, {"lab": [fid, fid], "sys": r["sys"]}))
    FW = wires_for(m, fj)
    settle(m, FW)
    out["fac"]["F"] = {"lib": "S", "wires": FW}
    print("factory", len(fj), "wires")
    s = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(HERE, "wiring-3d.json"), "w").write(s)
    print("wiring-3d.json", len(s) // 1024, "KB")


if __name__ == "__main__":
    main()
