"""Input filter of board v2 (schematic v4): ngspice runs.
1. AC: output impedance seen by the two bucks (at VIN_L and at VA_IN) with the 12 V source shorted,
   compared with the magnitude of the buck input impedance |Zin| = V^2 / P (negative resistance of a regulated converter).
2. Transient: constant-power loads (both bucks) with a load step -> does the filter ring or oscillate?
3. Hot plug: 12 V / 18 V applied through 1 m of cable to the board -> peak voltage at the buck inputs.
usage: python3 filt.py [ESR_C67] [L3_uH]
Values that are not known yet are parameters (see the table printed at the start)."""
import subprocess, sys, os, numpy as np

P = dict(
    Lcab=1.0e-6, Rcab=0.07,        # 1 m two-wire cable (loop inductance ~1 uH, 2 x AWG20) - estimate
    Rsrc=0.02,                     # bench supply / adapter output resistance - estimate
    Rfuse=0.015, Rq1=0.005,        # F1 cold resistance (NANO2 5 A, estimate), Q1 RDS(on) 4.7 mOhm max (datasheet)
    C1=47e-6, ESR1=0.30,           # C1 47 uF 35 V aluminium - ESR estimate until the part is fixed
    L3=2.2e-6, DCR3=0.009,         # filter inductor
    C67=220e-6, ESR67=0.20,        # damping electrolytic
    Ccer=6.5e-6, ESRcer=0.003, ESLcer=1e-9,   # one 10 uF 50 V 1210 X7R at 12 V DC bias (~65 % left, estimate)
    PB=5.2 * 4.0 / 0.90,           # buck B: 5.2 V x 4 A, efficiency 90 % (LMR33640 curve, estimate)
    PA=3.37 * 2.2 / 0.88,          # buck A: modem 2 A burst + 0.2 A rest, efficiency 88 % (estimate)
)
if len(sys.argv) > 1: P["ESR67"] = float(sys.argv[1])
if len(sys.argv) > 2: P["L3"] = float(sys.argv[2]) * 1e-6

def board(src):
    p = P
    return f"""
* source and cable
{src}
Rsrc in a {p['Rsrc']}
Lcab a b {p['Lcab']}
Rcab b c {p['Rcab']}
* fuse, reverse FET (on), TVS, C1
Rf c d {p['Rfuse']}
Rq d vinp {p['Rq1']}
Dtvs 0 vinp DTVS
.model DTVS D(BV=22.2 IBV=1m RS=0.55 CJO=3n)
C1 vinp n1 {p['C1']}
R1 n1 0 {p['ESR1']}
* filter
L3 vinp n3 {p['L3']}
R3 n3 vinl {p['DCR3']}
C67 vinl n4 {p['C67']}
R67 n4 0 {p['ESR67']}
* buck B input ceramics C3 C4 (2 x 10 uF)
Cb vinl nb {2*p['Ccer']}
Rb nb nb2 {p['ESRcer']/2}
Lb nb2 0 {p['ESLcer']/2}
* OR diode D3 and buck A input ceramics C16 C17
D3 vinl vain DSCH
.model DSCH D(IS=5u N=1.05 RS=0.03)
Ca vain na {2*p['Ccer']}
Ra na na2 {p['ESRcer']/2}
La na2 0 {p['ESLcer']/2}
"""

def run(net, name):
    open(name + ".cir", "w").write(net)
    r = subprocess.run(["ngspice", "-b", name + ".cir"], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
    return r

def load(fn):
    a = np.loadtxt(fn)
    return a

print("parameters:", {k: (f"{v:.3g}") for k, v in P.items()})

# ------------------------------------------------------------ 1. AC output impedance
for node in ("vinl", "vain"):
    net = board("Vs in 0 DC 12") + f"""
Iac 0 {node} DC 0 AC 1
* the load currents set the operating point of D3 (buck A draws {P['PA']/12:.2f} A at 12 V)
Ibias vain 0 DC {P['PA']/12:.3f}
Ibiasb vinl 0 DC {P['PB']/12:.3f}
.control
ac dec 200 100 10meg
wrdata ac_{node}.txt mag(v({node}))
.endc
.end
"""
    run(net, f"ac_{node}")
    a = load(f"ac_{node}.txt")
    f, z = a[:, 0], a[:, 1]
    k = np.argmax(z)
    print(f"Zout at {node}: peak {z[k]*1000:.0f} mOhm at {f[k]/1e3:.1f} kHz; at 400 kHz {np.interp(4e5, f, z)*1000:.1f} mOhm")
for vin in (9.0, 12.0):
    print(f"  buck input |Zin| = V^2/P at {vin:.0f} V: both bucks {vin**2/(P['PA']+P['PB']):.2f} Ohm, buck A alone {vin**2/P['PA']:.1f} Ohm")

# ------------------------------------------------------------ 1b. how much switching current reaches the cable
def cable_ratio(L3):
    keep = P["L3"]; P["L3"] = L3
    net = board("Vs in 0 DC 12") + f"""
Iac 0 vinl DC 0 AC 1
Ibias vain 0 DC {P['PA']/12:.3f}
.control
ac lin 1 400k 400k
print mag(i(Vs))
ac lin 1 1.2meg 1.2meg
print mag(i(Vs))
.endc
.end
"""
    r = run(net, "cab")
    P["L3"] = keep
    vals = [float(l.split("=")[1]) for l in r.stdout.splitlines() if "mag(i(vs))" in l.lower() and "=" in l]
    return vals
w, wo = cable_ratio(P["L3"]), cable_ratio(1e-9)
print(f"switching current reaching the 12 V cable (per 1 A at the buck B input): 400 kHz {w[0]*1e3:.2f} mA with L3, {wo[0]*1e3:.1f} mA without "
      f"-> {20*np.log10(wo[0]/w[0]):.0f} dB less; 1.2 MHz {20*np.log10(wo[1]/w[1]):.0f} dB less")

# ------------------------------------------------------------ 2. constant-power loads, load step
def cpl(vin, name):
    net = board(f"Vs in 0 DC {vin}") + f"""
* regulated converters as constant-power loads (current = P / V, smooth turn-off below 4 V)
Bb vinl 0 I = {P['PB']} * u(1) / max(V(vinl), 4) * (V(vinl) > 4 ? 1 : V(vinl)/4) * (time > 1m ? 1 : 0.25)
Ba vain 0 I = {P['PA']} / max(V(vain), 4) * (V(vain) > 4 ? 1 : V(vain)/4) * (time > 1.5m ? 1 : 0.3)
.ic v(vinp)={vin} v(vinl)={vin} v(vain)={vin-0.3}
.control
tran 0.5u 3m 0 0.5u uic
wrdata {name}.txt v(vinl) v(vain)
.endc
.end
"""
    run(net, name)
    a = load(name + ".txt")
    t, v = a[:, 0], a[:, 1]
    m = t > 2.5e-3
    after = v[(t > 1.0e-3) & (t < 1.4e-3)]
    print(f"constant-power step at {vin:.0f} V (buck B 25 % -> 100 % at 1 ms, buck A 30 % -> 100 % at 1.5 ms): "
          f"VIN_L min {after.min():.2f} V after the step, ripple in the last 0.5 ms {np.ptp(v[m])*1e3:.1f} mV p-p (settles = stable)")
    return a
c9 = cpl(9.0, "cpl9"); c12 = cpl(12.0, "cpl12")

# ------------------------------------------------------------ 3. hot plug
def hot(vin, name, c1=True):
    keep = P["C1"]
    if not c1: P["C1"] = 1e-12
    net = board(f"Vs in 0 PWL(0 0 1u 0 1.05u {vin})") + f"""
.options method=gear reltol=1e-3
.control
tran 50n 600u 0 50n
wrdata {name}.txt v(vinp) v(vinl) v(vain)
.endc
.end
"""
    run(net, name)
    P["C1"] = keep
    a = load(name + ".txt")
    print(f"hot plug {vin:.0f} V{'' if c1 else ' (without C1)'}: peak VIN_P {a[:,1].max():.1f} V, VIN_L {a[:,3].max():.1f} V, VA_IN {a[:,5].max():.1f} V "
          f"(LMR3363x/4x: recommended max 36 V, absolute max 38 V)")
    return a
h12 = hot(12, "hot12"); h18 = hot(18, "hot18"); h18n = hot(18, "hot18n", c1=False)
