"""Sheet 5 (supervisor MCU) - placement and wiring.  Coordinates are grid units (1.27 mm)."""

def draw(c):
    T, N, W, P = c.title, c.text, c.wire, c.P

    T("9. 監視マイコン（RP2040）", 12, 14)
    N("外付け部品は Hardware design with RP2040 の最小構成に合わせた。書き込みは J10（SWD）。USB と BOOTSEL はパッドのみ。", 12, 18)

    # ------------------------------------------------------------ RP2040
    c.place("U9", 150, 112)
    c.fields("U9", ref_at=(-17.0, 44.6), val_at=(-11.0, 44.6))

    # +1V1 (core supply from the internal regulator)
    N("内蔵レギュレータの出力 1.1V", 100, 58, 1.3)
    W(P("U9", "VREG_VOUT"), (146, 66))
    W(P("U9", "23"), (148, 66))
    W((148, 66), (114, 66))
    c.hang("C53", 138, 66)
    c.hang("C54", 130, 66)
    c.hang("C55", 122, 66)
    c.power((114, 66), "+1V1")

    # +3V3 (IOVDD x6, USB_VDD, ADC_AVDD, VREG_IN)
    N("3.3V 電源ピンのコンデンサ（IOVDD 6本・USB_VDD・ADC_AVDD に 100n、VREG_IN に 1u）", 170, 58, 1.3)
    W(P("U9", "1"), (152, 66))
    W(P("U9", "USB_VDD"), (154, 66))
    W(P("U9", "ADC_AVDD"), (156, 66))
    W(P("U9", "VREG_IN"), (158, 66))
    W((152, 66), (234, 66))
    c.power((163, 66), "+3V3")
    for i, ref in enumerate(("C52", "C56", "C57", "C58", "C59", "C60", "C61", "C62", "C63")):
        c.hang(ref, 170 + 8 * i, 66)

    # GPIO: names only (the other ends are on other sheets or in the small groups on the right)
    for i in range(26):
        c.stub("U9", f"GPIO{i}", 2)
    c.stub("U9", "GPIO26_ADC0", 2)
    c.stub("U9", "GPIO27_ADC1", 2)
    c.stub("U9", "GPIO28_ADC2", 2)
    W(P("U9", "GPIO29_ADC3"), (174, 142), (174, 146))
    c.tp("TP21", (174, 146), "d")

    W(P("U9", "GND"), (150, 150))
    c.power((150, 150), "GND")
    c.stub("U9", "TESTEN", 2)

    # RUN (reset) test point
    W(P("U9", "RUN"), (124, 82))
    c.tp("TP18", (124, 82))

    # ------------------------------------------------------------ USB (pads only)
    N("USB（パッドのみ）", 100, 80, 1.3)
    l, r = c.H("R82", 118, 86, left="MCU_USB_DP_R")
    W(P("U9", "USB_DP"), (126, 88), (126, 86), r)
    W(l, (111, 86))
    c.tp("TP19", (111, 86), "l")
    l, r = c.H("R83", 118, 92, left="MCU_USB_DM_R")
    W(P("U9", "USB_DM"), (126, 90), (126, 92), r)
    W(l, (111, 92))
    c.tp("TP20", (111, 92), "l")

    # ------------------------------------------------------------ QSPI flash
    N("フラッシュ 2MB（QSPI）", 60, 82, 1.3)
    c.place("U14", 70, 101, mirror="y")
    W(P("U14", "1"), P("U9", "QSPI_SS"))
    W(P("U14", "5"), P("U9", "QSPI_SD0"))
    W(P("U14", "2"), P("U9", "QSPI_SD1"))
    W(P("U14", "3"), P("U9", "QSPI_SD2"))
    W(P("U14", "7"), P("U9", "QSPI_SD3"))
    W(P("U14", "6"), (126, 98), (126, 108), P("U9", "QSPI_SCLK"))
    c.rise("R77", 88, 96)                            # pull-up of QSPI_SS
    t, _ = c.V("R78", 96, 93, top="BOOTSEL", pwr=False)
    W(t, (96, 88))
    c.tp("TP16", (96, 88))
    W(P("U14", "8"), (52, 96))
    c.power((52, 96), "+3V3")
    c.hang("C49", 52, 96)
    W(P("U14", "4"), (70, 113))
    c.power((70, 113), "GND")

    # ------------------------------------------------------------ crystal
    N("水晶 12MHz", 92, 114, 1.3)
    c.place("Y1", 110, 122, 270)
    c.fields("Y1", ref_at=(4.6, -2.7), val_at=(10.6, -2.7))
    W(P("U9", "XIN"), (96, 118))
    W(P("Y1", "1"), (110, 118))
    c.hang("C50", 96, 118)
    W(P("Y1", "4"), (104, 122))
    c.power((104, 122), "GND")
    W(P("Y1", "2"), (116, 122))
    c.power((116, 122), "GND")
    l, r = c.H("R81", 123, 126, left="XOUT_X")
    W(P("U9", "XOUT"), r)
    W(l, (110, 126), P("Y1", "3"))
    c.hang("C51", 110, 126)

    # ------------------------------------------------------------ SWD connector
    N("J10: 書き込み・デバッグ用（SWD）。1 = SWCLK、2 = GND、3 = SWDIO", 56, 162, 1.3)
    c.place("J10", 92, 146, mirror="y")
    l, r = c.H("R79", 112, 140, left="SWCLK_J")
    W(P("J10", "1"), (100, 144), (100, 140), l)
    W(r, (122, 140), (122, 134), P("U9", "SWCLK"))
    l, r = c.H("R80", 112, 152, left="SWDIO_J")
    W(P("J10", "3"), (100, 148), (100, 152), l)
    W(r, (126, 152), (126, 136), P("U9", "SWD"))
    W(P("J10", "2"), (104, 146))
    c.power((104, 146), "GND")
    W(P("J10", "MP"), (92, 154))
    c.power((92, 154), "GND")
    c.tp("TP17", (66, 150))
    c.power((66, 150), "GND")

    # ------------------------------------------------------------ LEDs and button
    N("表示 LED", 204, 92, 1.3)
    for y, lab, rr, dd, txt in ((100, "LED_STAT", "R84", "D8", "状態"),
                                (110, "LED_SIM2", "R85", "D9", "SIM2 を選択中"),
                                (120, "LED_ACT", "R86", "D10", "マイコン動作中")):
        c.label((210, y), lab, "l")
        l, r = c.H(rr, 217, y, left=lab)
        W((210, y), l)
        l2, r2 = c.H(dd, 227, y, left=lab + "_A")
        W(r, l2)
        W(r2, (234, y))
        c.power((234, y), "GND")
        N(txt, 238, y, 1.3)
    N("ボタン", 204, 131, 1.3)
    c.label((210, 138), "BTN", "l")
    c.place("SW1", 226, 138)
    W((210, 138), P("SW1", "1"))
    c.rise("R87", 216, 138)
    W(P("SW1", "2"), (234, 138))
    c.power((234, 138), "GND")
