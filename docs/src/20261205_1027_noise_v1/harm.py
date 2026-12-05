"""Which harmonics of the board's clocks fall into the EC25-J downlink bands and the GNSS bands."""
BANDS = {   # downlink (receive) ranges, MHz, 3GPP TS 36.101 / 25.101
    "B1": (2110, 2170), "B3": (1805, 1880), "B8": (925, 960), "B18": (860, 875),
    "B19": (875, 890), "B26": (859, 894), "B41": (2555, 2655),
    "GPS/QZSS L1・Galileo E1": (1573.374, 1577.466), "BeiDou B1I": (1559.052, 1563.144),
    "GLONASS L1": (1597.55, 1605.89),
}
SRC = {
    "水晶 12 MHz": 12.0, "RP2040 125 MHz（標準）": 125.0, "RP2040 133 MHz": 133.0, "RP2040 48 MHz（USB 用 PLL から）": 48.0,
    "QSPI クロック 62.5 MHz": 62.5, "USB HS 240 MHz（0101… の並び）": 240.0, "USB HS 480 MHz": 480.0,
}
import sys
for s, f in SRC.items():
    hits = []
    for name, (lo, hi) in BANDS.items():
        n0 = int(lo // f)
        for n in range(max(n0, 1), int(hi // f) + 2):
            if lo <= n * f <= hi:
                hits.append(f"{name}: {n}×={n * f:g}")
    if f < 20:
        per = {name: sum(1 for n in range(1, 400) if lo <= n * f <= hi) for name, (lo, hi) in BANDS.items()}
        print(s, "→ harmonics per band:", per)
    else:
        print(s, "→", "; ".join(hits) if hits else "none")
