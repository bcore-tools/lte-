"""Loss and temperature-rise estimate of the power parts (board v2).

Every input value carries its source.  'est' = estimate (no datasheet value).
Load case 'cont': Pi 5 at 5.2 V x 4.0 A continuous, modem 3.3 V x 1.1 A (EC25-J LTE max, HW design table 44) + 0.25 A rest of 3.3 V.
Load case 'peak': modem 2.0 A (worst burst assumed in the design), same 5 V load.
"""
import math

VIN = [9.0, 12.0]
V5, I5 = 5.2, 4.0                 # buck B output (design)
V3 = 3.3
I3 = {"cont": 1.1 + 0.25, "peak": 2.0 + 0.25}
FSW = 400e3                       # both bucks (RT 39.2k, SLUSEP7 table 8-1; LMR33630A fixed 400 kHz)
HOT = 1.35                        # RDS(on) at Tj ~100 C vs 25 C (est., typical silicon MOSFET +0.4 %/K)

# --- datasheet values
U2 = dict(rhs=0.078, rls=0.045, tsw=8e-9, rth_jedec=47.4, rth_evm=23.0)      # LMR51450 SLUSEP7 p.5 (RθJA), elec. char. (RDS-ON typ); tsw est.
U1 = dict(rhs=0.095, rls=0.066, rhs_max=0.160, rls_max=0.110, tsw=8e-9, rth=42.9)   # LMR33630 DDA SNVSAN3F p.7 (RDS-ON typ/max, RθJA)
U3 = dict(ron=0.0282, ron_max=0.045, rth_jedec=74.5, rth_evm=41.7)           # TPS25947 RON 12 V/3 A 25 C typ, max -40..125 C; RθJA (2)/(3)
U4 = dict(ron=0.020, ron_max=0.028, rth=72.3)                                # TPS22965 VBIAS 2.5 V table (worse than 3.3 V), RθJA SLVSBJ0F
L1 = dict(dcr_max=0.0233)                                                    # IHLP4040DZER6R8M01 DK listing (DCR max)
L2 = dict(dcr_max=0.030)                                                     # DFEG7030D-4R7M: est. (Murata spec read earlier: about 26 mOhm typ)
L3 = dict(dcr_max=0.009)                                                     # IHLP4040DZER2R2M01 DK listing
Q1 = dict(rds_max=0.0047)                                                    # XPH4R714MC 4.7 mOhm max @ -10 V
F1_RATED = 5.0                                                               # Bel 0680L5000-01
D3_RTH = 81.0                                                                # MBRA340 onsemi MBRA340T3/D Rev.12 p.2 (2in board, 1in pad)
# D3 VF: p.2 table 0.450 V max @3 A 25 C, 0.390 V @100 C; Fig.2 (max VF) read at 1 A 25 C: about 0.40 V (graph reading)
EFF_B = {9.0: 0.93, 12.0: 0.923}                                             # detail design v4 (TI efficiency graphs, 5 V 3 A)
EFF_A = {9.0: 0.935, 12.0: 0.926}


def buck_ic(v, vo, io, p, hot=HOT, rhs=None, rls=None):
    d = vo / v
    rh = (rhs or p["rhs"]) * hot
    rl = (rls or p["rls"]) * hot
    pc = io ** 2 * (d * rh + (1 - d) * rl)
    psw = 0.5 * v * io * 2 * p["tsw"] * FSW            # rise + fall, tsw each (est.)
    pq = v * 2e-3                                      # gate drive / quiescent at 400 kHz (est.)
    return pc + psw + pq


def run(vf_d3=0.40):
    rows = []
    for v in VIN:
        for case in ("cont", "peak"):
            i3 = I3[case]
            pa_out = V3 * i3
            pb_out = V5 * I5
            pin_b = pb_out / EFF_B[v]
            pin_a = pa_out / EFF_A[v]
            ia_in = pin_a / v
            iin = (pin_b + pin_a) / v + ia_in * vf_d3 / v      # D3 drop adds a little
            u2 = buck_ic(v, V5, I5, U2)
            u1 = buck_ic(v, V3, i3, U1)
            u1w = buck_ic(v, V3, i3, U1, hot=1.0, rhs=U1["rhs_max"], rls=U1["rls_max"])
            l1 = L1["dcr_max"] * I5 ** 2
            l2 = L2["dcr_max"] * i3 ** 2
            l3 = L3["dcr_max"] * iin ** 2
            q1 = Q1["rds_max"] * 1.5 * iin ** 2                  # x1.5 hot (est.)
            u3 = (U3["ron"] * HOT * I5 ** 2, U3["ron_max"] * I5 ** 2)
            u4 = U4["ron_max"] * i3 ** 2
            d3 = vf_d3 * ia_in
            rows.append(dict(v=v, case=case, iin=iin, f1=iin / F1_RATED, u2=u2, u1=u1, u1w=u1w, l1=l1, l2=l2, l3=l3, q1=q1,
                             u3=u3, u4=u4, d3=d3,
                             dT_u2=(u2 * U2["rth_evm"], u2 * U2["rth_jedec"]),
                             dT_u1=(u1 * U1["rth"], u1w * U1["rth"]),
                             dT_u3=(u3[0] * U3["rth_evm"], u3[1] * U3["rth_jedec"]),
                             dT_u4=u4 * U4["rth"], dT_d3=d3 * D3_RTH))
    return rows


if __name__ == "__main__":
    import sys
    vf = float(sys.argv[1]) if len(sys.argv) > 1 else 0.40
    print(f"D3 forward drop used: {vf} V")
    for r in run(vf):
        print(f"VIN {r['v']:4.1f} V {r['case']:4s}: input {r['iin']:.2f} A (F1 {r['f1'] * 100:.0f} % of 5 A)")
        print(f"   U2 {r['u2']:.2f} W  dTj {r['dT_u2'][0]:.0f}..{r['dT_u2'][1]:.0f} K (RθJA 23 EVM .. 47.4 JEDEC)")
        print(f"   U1 {r['u1']:.2f} W (typ x hot) / {r['u1w']:.2f} W (max RDS)  dTj {r['dT_u1'][0]:.0f}..{r['dT_u1'][1]:.0f} K (RθJA 42.9)")
        print(f"   U3 {r['u3'][0]:.2f}..{r['u3'][1]:.2f} W  dTj {r['dT_u3'][0]:.0f}..{r['dT_u3'][1]:.0f} K   U4 {r['u4']:.3f} W dTj {r['dT_u4']:.0f} K")
        print(f"   L1 {r['l1']:.2f} W  L2 {r['l2']:.2f} W  L3 {r['l3']:.3f} W  Q1 {r['q1']:.3f} W  D3 {r['d3']:.2f} W dTj {r['dT_d3']:.0f} K  (copper loss only for L)")
