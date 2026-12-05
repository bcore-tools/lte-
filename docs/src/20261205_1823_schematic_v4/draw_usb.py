"""Sheet 3 (USB) - placement and wiring.  Coordinates are grid units (1.27 mm)."""

JX = 24            # x of the three USB-C receptacles (their pins end at x = 36)
EX = 122           # x of the ESD arrays


def port(c, j, esd, y, tag, r_cc1, r_cc2, x_cc1=56):
    """One USB-C receptacle with its CC resistors and ESD array.
    Returns the start points of the D- and D+ lanes (D- is the upper one)."""
    W, P = c.wire, c.P
    c.place(j, JX, y)
    # shell and ground
    W(P(j, "A1"), (JX, y + 21))
    W(P(j, "S1"), (JX - 6, y + 20), (JX, y + 20))
    c.power((JX, y + 21), "GND")
    # CC pull-downs (the board is a device on every port)
    W(P(j, "B5"), (48, y - 6))
    c.hang(r_cc2, 48, y - 6)
    W(P(j, "A5"), (x_cc1, y - 8))
    c.hang(r_cc1, x_cc1, y - 8)
    c.label((38, y - 8), tag + "_CC1")
    c.label((38, y - 6), tag + "_CC2")
    # the two D+ pins and the two D- pins are joined; the pair steps down below the CC resistors
    W(P(j, "A6"), (38, y + 2))
    W(P(j, "B6"), (38, y + 4))
    W((38, y + 2), (38, y + 10))
    W(P(j, "A7"), (40, y - 2))
    W(P(j, "B7"), (40, y))
    W((40, y - 2), (40, y + 6))
    c.label((44, y + 6), tag + "_DMC")
    c.label((44, y + 10), tag + "_DPC")
    # common-mode choke (v4) between the connector side and the switches
    fl = {"USBPC": "FL1", "USBPIA": "FL2", "USBPIC": "FL3"}[tag]
    c.place(fl, 72, y + 8)
    a, b = P(fl, "1"), P(fl, "4")
    assert a[1] == y + 6 and b[1] == y + 10, (fl, a, b)
    W((40, y + 6), a)
    W((38, y + 10), b)
    dm, dp = P(fl, "2"), P(fl, "3")
    c.label((dm[0] + 4, y + 6), tag + "_DM")
    c.label((dp[0] + 4, y + 10), tag + "_DP")
    # ESD array: joined by net names (wiring it would need crossings in the pair)
    c.place(esd, EX, y - 10)
    c.fields(esd, val_at=(11.0, 11.3))          # clear of the GND pin
    for pin in ("1", "2", "4", "5"):
        c.stub(esd, pin, 2)
    c.power(P(esd, "3"), "GND")
    return dm, dp


def draw(c):
    T, N, W, P = c.title, c.text, c.wire, c.P

    T("6. USB の口（3つ）と切替", 12, 14)
    N("USB_MODE = Low: PC ↔ モデム（USB 直結）。High: モデム ↔ Raspberry Pi の USB-A、PC ↔ Raspberry Pi の USB-C（LAN 併用）。", 12, 18)
    N("USB_MODE はケーブルB の 5V（VBUS_PIA）で自動的に High になる。USB_FORCE = High で USB 直結に固定。", 12, 21.5)

    Y4, Y5, Y6 = 50, 114, 178

    # ------------------------------------------------------------ J4: PC port
    N("J4: PC 用（基板の外に出す）", 12, Y4 - 20, 1.8)
    dm4, dp4 = port(c, "J4", "U10", Y4, "USBPC", "R47", "R48")
    W(P("J4", "A4"), (98, Y4 - 12))
    c.label((98, Y4 - 12), "VBUS_PC", "u")
    c.hang("C45", 64, Y4 - 12)
    c.hang("R90", 96, Y4 - 12)
    c.hang("R53", 72, Y4 - 12)
    t, _ = c.V("R54", 72, Y4 - 1)
    W((72, Y4 - 6), t)
    t, _ = c.V("C46", 80, Y4 - 1)
    W(t, (80, Y4 - 5), (72, Y4 - 5))
    W((80, Y4 - 5), (84, Y4 - 5))
    c.label((84, Y4 - 5), "VBUS_PC_SNS")

    # ------------------------------------------------------------ J5: to the Raspberry Pi USB-A
    N("J5: Raspberry Pi の USB-A 行き（ケーブルB）", 12, Y5 - 20, 1.8)
    dm5, dp5 = port(c, "J5", "U11", Y5, "USBPIA", "R49", "R50")
    W(P("J5", "A4"), (44, Y5 - 12))
    c.label((44, Y5 - 12), "VBUS_PIA")

    # ------------------------------------------------------------ J6: to the Raspberry Pi USB-C
    N("J6: Raspberry Pi の USB-C 行き（ケーブルA）", 12, Y6 - 20, 1.8)
    dm6, dp6 = port(c, "J6", "U12", Y6, "USBPIC", "R51", "R52", x_cc1=62)
    W(P("J6", "A4"), (46, Y6 - 12))
    c.tp("TP12", (46, Y6 - 12))

    # ------------------------------------------------------------ switch 1: where the modem goes
    T("USB 切替 1: モデムの行き先", 186, 74, 1.9)
    c.place("U6", 200, 90, mirror="y")
    W(dm4, (180, Y4 + 6), (180, 88), P("U6", "7"))          # 1D-
    W(dp4, (176, Y4 + 10), (176, 86), P("U6", "1"))         # 1D+
    W(dm5, (160, Y5 + 6), (160, 92), P("U6", "6"))          # 2D-
    W(dp5, (156, Y5 + 10), (156, 90), P("U6", "2"))         # 2D+
    c.stub("U6", "3", 2)                                    # MDM_USB_DP
    c.stub("U6", "5", 2)                                    # MDM_USB_DM
    W(P("U6", "8"), (214, 94), (214, 98))                   # OE# = GND (always on)
    c.power((214, 98), "GND")
    W(P("U6", "9"), (190, 94), (190, 98))
    c.hang("C42", 190, 98)
    W((190, 98), (184, 98))
    c.power((184, 98), "+3V3")
    W(P("U6", "4"), (200, 100))
    c.power((200, 100), "GND")

    # mode logic: VBUS of cable B -> RC filter -> Schmitt buffer U16 -> USB_MODE (select of switch 1) and USB_MODE_N (OE# of switch 2)
    c.place("Q8", 286, 92)
    W(P("U6", "10"), P("Q8", "G"))                          # USB_MODE
    l, r = c.H("R46", 284, 106, left="USB_MODE")
    W((276, 92), (276, 106), l)
    W(r, (290, 106))
    c.label((290, 106), "USB_MODE_SNS")
    c.power(P("Q8", "S"), "GND")
    _, b = c.rise("R44", 288, 82)
    W(b, P("Q8", "D"))
    W((288, 85), (294, 85))
    c.label((294, 85), "USB_MODE_N")
    c.place("U16", 262, 125)
    c.fields("U16", ref_at=(-15.6, -8.6), val_at=(-10.8, -6.4))
    W(P("U16", "Y"), (272, 124), (272, 92))
    c.power(P("U16", "GND"), "GND")
    c.power(P("U16", "VCC"), "+3V3")
    c.V("C65", 284, 124)
    W(P("U16", "A"), (214, 124))                             # USB_MODE_RC
    a, _ = c.V("R42", 232, 121, top="VBUS_PIA", pwr=False)
    W(a, (232, 116))
    c.label((232, 116), "VBUS_PIA")
    c.hang("R43", 238, 124)
    c.hang("C44", 246, 124)
    c.place("Q7", 212, 128)
    c.power(P("Q7", "S"), "GND")
    W(P("Q7", "G"), (196, 128))
    c.label((196, 128), "USB_FORCE", "l")
    c.hang("R45", 202, 128)

    # ------------------------------------------------------------ switch 2: PC port <-> Raspberry Pi USB-C
    T("USB 切替 2: PC 用の口 ↔ Raspberry Pi の USB-C（LAN 併用のときだけ通す）", 150, 158, 1.9)
    c.place("U7", 200, 176, mirror="y")
    W(dm6, (172, Y6 + 6), (172, 174), P("U7", "7"))         # 1D-
    W(dp6, (176, Y6 + 10), (176, 172), P("U7", "1"))        # 1D+
    c.stub("U7", "3", 2)                                    # USBPC_DP
    c.stub("U7", "5", 2)                                    # USBPC_DM
    W(P("U7", "10"), (224, 178))                            # S = GND: port 1
    c.power((224, 178), "GND")
    c.stub("U7", "8", 2)                                    # OE# = USB_MODE_N
    W(P("U7", "9"), (190, 180), (190, 184))
    c.hang("C43", 190, 184)
    W((190, 184), (184, 184))
    c.power((184, 184), "+3V3")
    W(P("U7", "4"), (200, 186))
    c.power((200, 186), "GND")
