"""Placement plan for board v2 (65 x 85.5 mm): hand-placed power stage, modem decoupling and crystal (cells.py) + automatic placement of the rest."""
import cells
from plan import BLOCKS as _BLOCKS, PARENT, rng       # block lists and capacitor parents of the fit study
W, H, GAP = cells.W, cells.H, 0.6
YS = 28.25
FIXED = {
    "H1": (3.5, 4.0, 0, "F"), "H2": (61.5, 4.0, 0, "F"), "H3": (3.5, 53.0, 0, "F"), "H4": (61.5, 53.0, 0, "F"),
    "J11": (8.37, 5.27, 270, "B"), "J1": (58.0, YS, 90, "F"),
    "H5": (9.95, YS + 12.1, 0, "F"), "H6": (9.95, YS - 12.1, 0, "F"),
    "J6": (17.5, H - 2.3, 0, "F"), "J4": (30.0, H - 2.3, 0, "F"), "J5": (42.5, H - 2.3, 0, "F"),
    "J2": (65.0, 63.5, 270, "B"), "J3": (0.0, 62.9, 90, "B"),
    "J8": (57.0, H - 3.7, 0, "F"), "U9": (38.0, 62.3, 0, "F"),
}
FIXED.update(cells.PLACE)
# parts in the strip between the 40-pin header and the card: positions of the first automatic run (0.15 mm spacing)
# (v2: C28 moved into this strip; R74-R76, TP15, C48 are placed automatically again)
FIXED.update({'U13': (38.95, 9.775, 0, 'F'), 'J9': (19.975, 9.875, 0, 'F'), 'JP3': (33.35, 11.225, 0, 'F'), 'R70': (25.005, 12.045, 0, 'F'), 'R71': (27.105, 12.045, 0, 'F'), 'R72': (15.345, 11.105, 90, 'F')})
KEEPOUT = [("F", 0.0, YS - 15.5, 52.38, YS + 15.5, "card"), ("B", 0.5, 7.5, 64.0, 50.0, "cooler")]
KEEPOUT += [(s, x0, y0, x1, y1, None) for (s, x0, y0, x1, y1) in cells.KEEP]
# room for the vias of the MCU pins: nothing on the back under U9 and its surroundings, a free ring around U9 on the top side
KEEPOUT += [("B", 32.0, 56.3, 44.0, 68.3, None), ("F", 32.5, 56.8, 43.5, 67.8, None)]
T1 = ("F", 7.1, 6.9, 52.2, 12.9)
T2 = ("F", 52.5, 6.9, 64.5, 12.0)
RF = ("F", 0.5, 43.9, 64.5, H - 0.5)
RB = ("B", 0.5, 50.3, 64.5, H - 0.5)
REG = {"host": [T1, T2, RF, RB],
       "USB": [("F", 0.5, 54.0, 50.0, H - 0.5), ("B", 0.5, 50.3, 50.0, H - 0.5)],          # left of the modem side
       "modem signals": [("F", 44.0, 43.9, 64.5, H - 0.5), ("B", 44.0, 50.3, 64.5, H - 0.5)]}
_ORDER = ["power in", "buck 5.2 V", "eFuse", "buck 3.3 V", "modem supply", "MCU", "modem signals", "USB", "SIM", "host"]
BLOCKS = sorted([(name, refs, REG.get(name, [RF, RB])) for name, refs, _ in _BLOCKS], key=lambda b: _ORDER.index(b[0]))
TARGET = {"Y1": (38.0, 68.6), "U5": (57.5, 58.8), "J8": (56.6, H - 3.9), "U13": (40.0, 10.0), "J9": (20.0, 10.0),
          "U6": (36.0, 69.5), "U7": (26.0, 68.5), "J10": (53.0, 68.5), "SW1": (62.0, 69.5)}
