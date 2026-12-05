"""Sheet 2 (modem and SIM) - placement and wiring.  Coordinates are grid units (1.27 mm)."""

def draw(c):
    T, N, W, P = c.title, c.text, c.wire, c.P

    # ------------------------------------------------------------ 4. modem socket
    T("4. モデムソケット（mini PCIe 52ピン）", 12, 14)
    N("ピン名は EC25 Series Mini PCIe Hardware Design V2.6 による。24番は標準で未接続（R の実装で 3.3V）。", 12, 18)
    JX, JY = 64, 66
    LB, RB, RAIL = 30, 104, 100           # ground columns left / right of J1, +3V3_MDM rail below J1
    c.place("J1", JX, JY)
    gl, gr = [], []
    for n in range(1, 53):
        net = c.net("J1", n)
        if net is None or net == "+3V3_MDM" or n in (1, 6, 16, 44):
            continue
        x, y = P("J1", n)
        if net != "GND":
            c.stub("J1", n, 2)                       # signal: short stub and net name
        elif n == 43:
            W((x, y), (x - 4, y))
            c.power((x - 4, y), "GND")
        elif n % 2:
            W((x, y), (LB, y))
            gl.append(y)
        else:
            W((x, y), (RB, y))
            gr.append(y)
    W((LB, min(gl)), (LB, 85))
    c.power((LB, 85), "GND")
    W((RB, min(gr)), (RB, 95))
    c.power((RB, 95), "GND")
    c.power(P("J1", "MP"), "GND")                    # hold-down tabs of the socket
    # WAKE# with its pull-up
    x, y = P("J1", 1)
    W((x, y), (x - 10, y))
    c.rise("R25", x - 6, y, top="+3V3")
    c.label((x - 10, y), "MDM_WAKE#", "l")
    # USIM_PRESENCE: name one row lower, clear of the MDM_LED# label above it
    x, y = P("J1", 44)
    W((x, y), (x + 4, y), (x + 4, y + 3))
    c.label((x + 4, y + 3), "USIM_PRES")
    # 3.3 V pins and the supply rail with its capacitors
    c.stub("J1", 2, 4)
    a, b = P("J1", 39), P("J1", 41)
    W(a, (36, a[1]))
    W(b, (36, b[1]))
    W((36, a[1]), (36, RAIL), (148, RAIL))
    p = P("J1", 52)
    W(p, (94, p[1]), (94, RAIL))
    for ref, x in (("C27", 43), ("C28", 53), ("C29", 63), ("C30", 71), ("C31", 80), ("C32", 88)):
        c.hang(ref, x, RAIL)
    c.power((113, RAIL), "+3V3_MDM")
    _, b = c.hang("R24", 124, RAIL, top="+3V3_MDM")
    W(b, (124, RAIL + 8), (126, RAIL + 8))
    c.label((126, RAIL + 8), "MDM_P24")
    # network LED (LED_WWAN# sinks current)
    c.hang("R26", 138, RAIL)
    t, k = c.V("D7", 138, RAIL + 12, top="LED_NET_A")
    W((138, RAIL + 6), t)
    c.hang("R27", 148, RAIL)
    W((148, RAIL + 6), (148, RAIL + 17), (138, RAIL + 17))
    W(k, (138, RAIL + 17))
    W((148, RAIL + 17), (152, RAIL + 17))
    c.label((152, RAIL + 17), "MDM_LED#")
    # card fixing: two M2 spacers at the card holes
    for ref, x in (("H5", 66), ("H6", 76)):
        c.place(ref, x, 120)
        c.fields(ref, hide_val=True)
    W((66, 122), (76, 122), (82, 122))
    c.power((82, 122), "GND")
    N("H5・H6: カード固定用の M2 スペーサ（表面実装、GND に接続）。高さはソケットの実物を測って決める。", 88, 120, 1.2)
    # second set of supply capacitors (v4): placed next to J1 pins 39/41/52 on the board
    N("C68〜C71: J1 の 39・41・52 番ピン側のコンデンサ（基板ではそのピンのすぐそばに置く。C29〜C32 は 2 番ピン側）", 12, 128, 1.2)
    c.power((20, 134), "+3V3_MDM")
    W((20, 134), (50, 134))
    for ref, x in (("C68", 26), ("C69", 34), ("C70", 42), ("C71", 50)):
        c.hang(ref, x, 134)
    c.place("J12", 80, 136)
    W(P("J12", "1"), (72, P("J12", "1")[1]))
    c.power((72, P("J12", "1")[1]), "+3V3_MDM")
    W(P("J12", "2"), (72, P("J12", "2")[1]), (72, P("J12", "2")[1] + 3))
    c.power((72, P("J12", "2")[1] + 3), "GND")
    N("J12: 試験用（実装しない）。R93 を外して外部の 3.3V を入れる", 88, 136, 1.2)

    # ------------------------------------------------------------ control lines
    N("制御線はトランジスタで Low に引く（マイコンの端子は直接つながない）", 12, 150)
    def cell(q, r, x, y, tp=None):
        c.place(q, x, y)
        W(P(q, "G"), (x - 14, y))
        c.label((x - 14, y), c.net(q, "G"), "l")
        c.hang(r, x - 9, y)
        c.power(P(q, "S"), "GND")
        W(P(q, "D"), (x + 2, y - 8), (x + 8, y - 8))
        c.label((x + 8, y - 8), c.net(q, "D"))
        if tp:
            c.tp(tp, (x + 2, y - 8))
            c.fields(tp, hide_val=True)
    cell("Q3", "R28", 42, 170, "TP10")
    cell("Q4", "R29", 90, 170, "TP11")
    cell("Q5", "R30", 138, 170)
    cell("Q6", "R31", 186, 170)

    # ------------------------------------------------------------ 5. SIM switch
    T("5. SIM の切替（Sel = Low で SIM1）", 146, 14)
    SX, SY = 180, 80
    c.place("U5", SX, SY)
    v, d = P("U5", "VSIM"), P("U5", "DAT")
    W(v, (SX - 38, v[1]))
    c.label((SX - 38, v[1]), "USIM_VDD", "l")
    W(d, (SX - 38, d[1]))
    c.label((SX - 38, d[1]), "USIM_DATA", "l")
    c.V("R33", SX - 32, (v[1] + d[1]) // 2, top="USIM_VDD", pwr=False)
    c.stub("U5", "RST", 2)
    c.stub("U5", "CLK", 2)
    s = P("U5", "Sel")
    W(s, (SX - 34, s[1]))
    c.hang("R32", SX - 30, s[1])
    c.label((SX - 34, s[1]), "SIM_SEL", "l")
    vc = P("U5", "VCC")
    W(vc, (SX - 20, vc[1]), (SX - 20, SY + 16), (SX - 24, SY + 16))
    c.power((SX - 24, SY + 16), "+3V3")
    c.hang("C33", SX - 20, SY + 16)
    g = P("U5", "GND")
    W(g, (g[0], g[1] + 2))
    c.power((g[0], g[1] + 2), "GND")

    XR, XC, XD, XA, XB, XJ = SX + 34, SX + 44, SX + 56, SX + 74, SX + 78, SX + 96
    def sim(k, j, esd, rs, cs, cv, rcd, lanes, cols, jy):
        s = f"SIM{k}"
        c.place(j, XJ, jy)
        c.place(esd, XD, jy, 270)
        c.fields(esd, ref_at=(7.9, -1.3), val_at=(12.2, 1.3))
        jp = {"VSIM": P(j, "C1"), "RST": P(j, "C2"), "CLK": P(j, "C3"), "DAT": P(j, "C7")}
        for sig in ("VSIM", "RST", "CLK", "DAT"):
            u = P("U5", f"{k}{sig}")
            ly, cx = lanes[sig], cols[sig]
            xin = XB if sig in ("VSIM", "DAT") else XA
            if sig == "VSIM":
                W(u, (cx, u[1]), (cx, ly), (xin, ly), (xin, jp[sig][1]), jp[sig])
                c.hang(cv, XC, ly)
            else:
                i = ("RST", "CLK", "DAT").index(sig)
                l, r = c.H(rs[i], XR, ly, left=f"{s}_{sig}")
                W(u, (cx, u[1]), (cx, ly), l)
                W(r, (xin, ly), (xin, jp[sig][1]), jp[sig])
                c.hang(cs[i], XC, ly)
        # ESD array: K2 / K3 reach the neighbouring lanes, K1 / K4 cross one lane
        k1, k2, k3, k4 = P(esd, "K1"), P(esd, "K2"), P(esd, "K3"), P(esd, "K4")
        W(k1, (k1[0], lanes["VSIM"]))
        W(k2, (k2[0], lanes["RST"]))
        W(k3, (k3[0], lanes["CLK"]))
        W(k4, (k4[0], lanes["DAT"]))
        a = P(esd, "A")
        W(a, (a[0] - 2, a[1]))
        c.power((a[0] - 2, a[1]), "GND")
        cd = P(j, "CD")
        W(cd, (cd[0] + 10, cd[1]))
        c.rise(rcd, cd[0] + 6, cd[1], top="+3V3")
        c.label((cd[0] + 10, cd[1]), f"{s}_CD")
        g1, g2 = P(j, "C5"), P(j, "SH")
        W(g1, (g1[0], g1[1] + 2), (g2[0], g2[1] + 2), g2)
        c.power((g1[0] + 1, g1[1] + 2), "GND")
        T(f"SIM{k} ソケット（nanoSIM）", XD + 2, lanes["VSIM"] - 4, 1.9)

    sim(1, "J2", "D21", ("R34", "R35", "R36"), ("C34", "C35", "C36"), "C37", "R37",
        dict(VSIM=26, RST=36, CLK=56, DAT=66), dict(VSIM=SX + 14, RST=SX + 18, CLK=SX + 22, DAT=SX + 26), 46)
    sim(2, "J3", "D22", ("R38", "R39", "R40"), ("C38", "C39", "C40"), "C41", "R41",
        dict(VSIM=94, RST=104, CLK=124, DAT=134), dict(DAT=SX + 14, CLK=SX + 18, RST=SX + 22, VSIM=SX + 26), 114)
