"""Clock harmonics against the downlink blocks of Japanese operators in the EC25-J bands.
Operator blocks are from secondary sources (MIC documents seen only as search summaries) -> treat as estimates."""
OPS = [  # (band, operator, lo, hi)  MHz downlink
    ("B1", "KDDI", 2110, 2130), ("B1", "ドコモ", 2130, 2150), ("B1", "ソフトバンク", 2150, 2170),
    ("B3", "KDDI", 1805, 1825), ("B3", "楽天", 1825, 1845), ("B3", "ソフトバンク", 1845, 1860), ("B3", "ドコモ（東名阪）／楽天（その他）", 1860, 1880),
    ("B8", "ソフトバンク", 945, 960), ("B18/26", "KDDI", 860, 875), ("B19/26", "ドコモ", 875, 890),
    ("B41", "WCP（ソフトバンク系）", 2555, 2575),  # WCP 2545-2575, cut to the B41 range of the Quectel table (2555-)
    ("B41", "地域 BWA", 2575, 2595), ("B41", "UQ（KDDI 系）", 2595, 2645),
]
SRC = [("clk_sys 125 MHz（標準）", 125.0), ("clk_sys 48 MHz", 48.0), ("QSPI 62.5 MHz（標準）", 62.5), ("QSPI 12 MHz（48÷4）", 12.0),
       ("USB HS 240 MHz", 240.0), ("USB HS 480 MHz", 480.0)]
for name, f in SRC:
    hits = []
    for b, op, lo, hi in OPS:
        for n in range(1, 400):
            h = n * f
            if lo < h < hi:                       # block edges are guard bands: count only inside
                hits.append(f"{b} {op} {n}×={h:g}")
    print(name, "→", "; ".join(hits) if f > 20 else f"{len(hits)} lines inside operator blocks")
# search: clk_sys values reachable from PLL_USB/PLL_SYS that avoid all operator blocks up to 2.7 GHz
ok = []
for fx in range(1000, 13400):            # 10.00 .. 133.99 MHz in 10 kHz steps
    f = fx / 100
    if not any(lo < n * f < hi for _, _, lo, hi in OPS for n in range(1, int(2700 / f) + 2)):
        ok.append(f)
print("clk_sys values 10-134 MHz (10 kHz steps) avoiding every operator block:", len(ok), ok)
