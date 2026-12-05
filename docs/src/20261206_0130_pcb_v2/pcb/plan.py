"""Board plan for the fit study.  OPT (given from outside): "A" = HAT+ size, both sides populated;
"L" = outline extended to the left by E mm (written in the coordinates of the HAT+ part, then shifted);
"B" = outline extended at the bottom (the side of the Raspberry Pi's HDMI / USB-C edge) by E mm, nothing above the Active Cooler.
Coordinates: origin = top-left corner of the board seen from the top side, x right, y down (40-pin header at the top)."""
OPT = globals().get("OPT", "B")
_E = globals().get("E")
E = (_E if _E is not None else 22.0) if OPT == "B" else 0.0
EL = (_E if _E is not None else 26.0) if OPT == "L" else 0.0   # option L: extended to the left (beyond the Pi's SD card edge)
W, H = 65.0 + EL, 56.5 + E
GAP = globals().get("GAP", 0.15)
YB = H

def rng(prefix, a, b):
    return [f"{prefix}{i}" for i in range(a, b + 1)]

# ---- parts placed by hand ---------------------------------------------------------------------------------
YS = 28.25 if OPT in "BL" else 23.5            # y of the socket centre (option A: card moved towards the header)
FIXED = {
    "H1": (3.5, 4.0, 0, "F"), "H2": (61.5, 4.0, 0, "F"), "H3": (3.5, 53.0, 0, "F"), "H4": (61.5, 53.0, 0, "F"),
    "J11": (8.37, 5.27, 270, "B"),            # pin 1 above the Raspberry Pi's pin 1
    "J1": (58.0, YS, 90, "F"),                # card goes to the left
    "H5": (9.95, YS + 12.1, 0, "F"), "H6": (9.95, YS - 12.1, 0, "F"),
}
KEEPOUT = [("F", 0.0, YS - 15.5, 52.38, YS + 15.5, "card")]

if OPT == "B":
    T1 = ("F", 7.1, 6.9, 52.2, 12.9)          # between the header pads and the card
    T2 = ("F", 52.5, 6.9, 64.5, 12.0)
    KEEPOUT.append(("B", 0.5, 7.5, 64.0, 50.0, "cooler"))
    FIXED.update({
        "C28": (58.5, 9.45, 0, "F"),          # 330 uF next to socket pin 52
        "C27": (58.0, 47.2, 0, "F"),          # 330 uF next to socket pin 2
        "J7": (3.6, YB - 6.3, 0, "F"),
        "J6": (17.5, YB - 2.3, 0, "F"), "J4": (30.0, YB - 2.3, 0, "F"), "J5": (42.5, YB - 2.3, 0, "F"),
        "J2": (65.0, 63.5, 270, "B"), "J3": (0.0, 63.5, 90, "B"),
    })
    TS = ("F", 0.5, 43.9, 64.5, YB - 0.5)
    BS = ("B", 0.5, 50.2, 64.5, YB - 0.5)
    R_PWR = [("F", 0.5, 43.9, 34.0, YB - 0.5), ("B", 0.5, 50.2, 40.0, YB - 0.5)]
    R_MDM = [("F", 34.0, 43.9, 64.5, 57.0), T2, ("B", 30.0, 50.2, 64.5, 58.0)]
    R_SIM = [BS]
    R_USB = [("F", 10.0, 62.0, 64.5, YB - 0.5), ("B", 10.0, 62.0, 64.5, YB - 0.5)]
    R_MCU = [("F", 30.0, 52.0, 64.5, YB - 8.0), ("B", 14.0, 52.0, 52.0, YB - 0.5)]
    R_HOST = [T1, T2, ("F", 44.0, 56.0, 64.5, YB - 0.5)]
    TARGET = {"U2": (10.0, 58.0), "L1": (9.0, 48.5), "Q1": (14.0, 71.0), "F1": (6.0, 64.5), "C1": (17.0, 64.0),
              "U3": (22.0, 54.0), "U1": (27.0, 47.0), "L2": (20.0, 47.5), "U4": (48.0, 47.0),
              "U9": (42.0, 60.0), "U5": (33.0, 62.0), "J8": (57.0, 60.5), "U13": (40.0, 10.0), "J9": (20.0, 10.0),
              "U6": (36.0, 68.0), "U7": (27.0, 68.0), "J10": (53.0, 68.0), "SW1": (61.0, 70.0)}
elif OPT == "L":
    T1 = ("F", 7.1, 6.9, 52.2, 12.9)
    T2 = ("F", 52.5, 6.9, 64.5, 12.0)
    KEEPOUT.append(("B", 0.5, 7.5, 64.0, 50.0, "cooler"))
    XE = -EL                                   # left edge of the board
    FIXED.update({
        "C28": (58.5, 9.45, 0, "F"), "C27": (58.0, 47.2, 0, "F"),
        "J7": (XE + 3.6, 6.2, 0, "F"),
        "J4": (XE + 2.3, 19.5, 270, "F"), "J5": (XE + 2.3, 31.5, 270, "F"), "J6": (XE + 2.3, 43.5, 270, "F"),
        "J3": (XE + 19.5, 0.0, 0, "B"),        # SIM 1: back, top edge of the extension
        "J2": (XE + 15.5, 56.5, 180, "B"),     # SIM 2: back, bottom edge of the extension
        "J8": (20.0, 52.2, 0, "F"),
    })
    EF = ("F", XE + 0.5, 0.5, 0.3, 56.0)
    EB = ("B", XE + 0.5, 0.5, 0.3, 56.0)
    TS = ("F", 0.5, 43.9, 64.5, 56.0)
    BS = ("B", 6.6, 50.2, 58.4, 56.0)
    R_PWR = [EF, ("B", XE + 0.5, 0.5, 0.3, 30.0)]
    R_MDM = [("F", 30.0, 43.9, 64.5, 56.0), T2, ("B", 30.0, 50.2, 58.4, 56.0)]
    R_SIM = [EB]
    R_USB = [EB, EF, ("F", 6.6, 43.9, 30.0, 56.0)]
    R_MCU = [EB, ("F", 6.6, 43.9, 40.0, 56.0), BS]
    R_HOST = [T1, T2, TS, BS, EB]
    TARGET = {"Q1": (XE + 15.5, 4.0), "F1": (XE + 15.5, 9.5), "C1": (XE + 24.0, 5.0), "U2": (XE + 16.0, 16.0),
              "L1": (XE + 20.0, 26.0), "U3": (-3.5, 16.0), "U1": (XE + 16.0, 38.0), "L2": (XE + 22.0, 48.0),
              "U4": (48.0, 47.0), "U9": (-8.0, 36.0), "U5": (XE + 18.0, 21.0), "J8": (22.0, 49.5),
              "U13": (40.0, 10.0), "J9": (20.0, 10.0), "U6": (XE + 14.0, 30.0), "U7": (XE + 14.0, 40.0),
              "J10": (40.0, 49.0), "SW1": (48.0, 53.5)}
else:
    FIXED.update({
        "C27": (58.0, 42.5, 0, "F"), "C28": (58.0, 47.45, 0, "F"),
        "J7": (9.2, 50.6, 0, "F"), "J4": (22.0, YB - 2.3, 0, "F"), "J5": (33.4, YB - 2.3, 0, "F"),
        "J6": (2.3, 43.7, 90, "B"),            # on the back, at the left edge, next to the Raspberry Pi's USB-C
        "J3": (0.0, 23.5, 90, "B"),            # SIM 1: back, left edge, between the two card spacers
        "J2": (45.9, 56.5, 180, "B"),          # SIM 2: back, bottom edge
        "J8": (40.0, 11.0, 0, "B"),
    })
    TS = ("F", 0.5, 39.2, 64.5, 56.0)
    BM = ("B", 0.5, 7.3, 64.5, 56.0)
    R_PWR = [("B", 14.5, 22.0, 46.0, 56.0), ("B", 14.5, 7.3, 46.0, 30.0)]
    R_MDM = [("F", 40.0, 39.2, 64.5, 51.0), ("B", 40.0, 7.3, 64.5, 56.0)]
    R_SIM = [BM]
    R_USB = [("F", 14.0, 39.2, 53.0, 56.0), ("B", 6.0, 34.0, 40.0, 56.0)]
    R_MCU = [("B", 14.5, 7.3, 64.5, 46.0), TS]
    R_HOST = [BM]
    TARGET = {"U2": (22.0, 40.0), "L1": (22.0, 30.0), "Q1": (17.0, 51.0), "F1": (12.0, 47.5), "C1": (27.0, 51.5),
              "U3": (33.0, 40.0), "U1": (36.0, 31.0), "L2": (36.0, 23.0), "U4": (52.0, 46.0),
              "U9": (52.0, 22.0), "U5": (22.0, 20.0), "U13": (28.0, 10.5), "J9": (18.5, 10.5),
              "U6": (30.0, 43.0), "U7": (22.0, 43.0), "J10": (60.0, 11.0), "SW1": (61.0, 47.0)}

if OPT == "L":                                  # shift everything so that the left edge of the board is x = 0
    FIXED = {r: (x + EL, y, rot, side) for r, (x, y, rot, side) in FIXED.items()}
    KEEPOUT = [(s_, x0 + EL, y0, x1 + EL, y1, lab) for (s_, x0, y0, x1, y1, lab) in KEEPOUT]
    TARGET = {r: (x + EL, y) for r, (x, y) in TARGET.items()}
    _sh = lambda regs: [(s_, x0 + EL, y0, x1 + EL, y1) for (s_, x0, y0, x1, y1) in regs]
    R_PWR, R_MDM, R_SIM, R_USB, R_MCU, R_HOST = map(_sh, (R_PWR, R_MDM, R_SIM, R_USB, R_MCU, R_HOST))

# ---- functional blocks (placement order inside a block: listed order, parts with a placed neighbour first) -----
BLOCKS = [
    ("power in", ["J7", "F1", "Q1", "C1", "D2", "L3", "C67", "D1", "R1", "TP1", "TP2"], R_PWR),
    ("buck 5.2 V", ["U2", "L1", "C3", "C4", "C8", "C9", "C10", "C11", "C5", "C6", "C7", "Q2", "R4", "R5", "R7", "R8", "R9",
                    "R88", "R95", "R96", "TP22", "TP3"], R_PWR),
    ("eFuse", ["U3", "C13", "C12", "C14", "C72"] + rng("R", 10, 14) + ["R97", "R98", "R89", "TP4", "TP8"], R_PWR),
    ("buck 3.3 V", ["U1", "L2", "D3", "D4", "C16", "C17", "C21", "C22", "C23", "C24", "C18", "C19", "C20", "C64", "R17", "R18",
                    "R19", "TP5", "TP9", "TP6", "R23", "D6"], R_PWR),
    ("modem supply", ["U4", "R93", "R94", "C27", "C28", "C29", "C25", "R20", "TP7", "C30", "C31", "C32", "C68", "C69", "C70", "C71", "J12"], R_MDM),
    ("modem signals", ["Q3", "Q4", "Q5", "Q6", "D7", "R24", "R25", "R26", "R27", "R33", "R56", "R60", "R61", "R62", "R63", "R65",
                       "R66", "R67", "R69", "TP10", "TP11", "TP13", "TP14"], R_MDM),
    ("SIM", ["J2", "J3", "U5", "D21", "D22", "C33", "C37", "C41", "R32", "R34", "R35", "R36", "R38", "R39", "R40",
             "C34", "C35", "C36", "R37", "C38", "C39", "C40", "R41"], R_SIM),
    ("USB", ["J4", "J5", "J6", "FL1", "FL2", "FL3", "U6", "U7", "U10", "U11", "U12", "U16", "D5", "JP1", "Q7", "Q8", "C45", "R47", "R48", "R53", "R90",
             "C44", "R42", "R43", "R49", "R50", "R51", "R52", "TP12", "R46", "R44", "R45", "C42", "C43", "C65"], R_USB),
    ("MCU", ["U9", "Y1", "U14", "C53", "C54", "C55", "C52"] + rng("C", 56, 63) + ["C49", "C50", "C51", "J10", "SW1", "C2", "C15",
             "C26", "C46", "D8", "D9", "D10", "R2", "R3", "R6", "R15", "R16", "R21", "R22"] + rng("R", 28, 31) + ["R54", "R73"]
            + rng("R", 77, 87) + ["R92", "TP16", "TP18", "TP19", "TP20", "TP21", "TP17"], R_MCU),
    ("host", ["J8", "U13", "J9", "U8", "U15", "Q9", "JP2", "JP3", "D23", "D24", "R55", "R57", "R58", "R59", "R64", "R68", "R91",
              "R70", "R71", "R74", "R75", "R72", "R76", "TP15", "C47", "C48", "C66"], R_HOST),
]

PARENT = {"C3": ("U2", "VIN_P"), "C4": ("U2", "VIN_P"), "C5": ("U2", "VIN_P"),
          "C8": ("L1", "+5V2"), "C9": ("L1", "+5V2"), "C10": ("L1", "+5V2"), "C11": ("L1", "+5V2"),
          "C13": ("U3", "+5V"), "C14": ("U3", "+5V"), "TP4": ("U3", "+5V"), "R89": ("U3", "+5V"), "TP8": ("U3", "+5V2"),
          "D2": ("Q1", "VIN_P"), "C1": ("Q1", "VIN_P"), "TP1": ("Q1", "VIN_P"), "TP2": ("J7", "GND"), "TP3": ("U2", "GND"),
          "D3": ("U1", "VA_IN"), "D4": ("U1", "VA_IN"), "C16": ("U1", "VA_IN"), "C17": ("U1", "VA_IN"), "C18": ("U1", "VA_IN"),
          "TP9": ("U1", "VA_IN"), "C21": ("L2", "+3V3"), "C22": ("L2", "+3V3"), "C23": ("L2", "+3V3"), "C24": ("L2", "+3V3"),
          "TP6": ("L2", "+3V3"), "TP7": ("U4", "+3V3_MDM"),
          "C29": ("J1", "+3V3_MDM"), "C30": ("J1", "+3V3_MDM"), "C31": ("J1", "+3V3_MDM"), "C32": ("J1", "+3V3_MDM"),
          "C68": ("J1", "+3V3_MDM"), "C69": ("J1", "+3V3_MDM"), "C70": ("J1", "+3V3_MDM"), "C71": ("J1", "+3V3_MDM"), "C25": ("U4", "GND"),
          "C33": ("U5", "+3V3"), "C42": ("U6", "+3V3"), "C43": ("U7", "+3V3"), "C65": ("U16", "+3V3"),
          "C47": ("U8", "+3V3_MDM"), "C48": ("U13", "+3V3_PI"), "C66": ("U15", "+3V3_MDM"), "C49": ("U14", "+3V3"),
          "C52": ("U9", "+3V3"), "C53": ("U9", "+1V1"), "C54": ("U9", "+1V1"), "C55": ("U9", "+1V1"), "TP17": ("U9", "GND")}
PARENT.update({f"C{i}": ("U9", "+3V3") for i in range(56, 64)})
