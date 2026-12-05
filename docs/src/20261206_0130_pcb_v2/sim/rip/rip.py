"""Ripple current in C67 (and C1, cable) from the switching input current of both bucks.
Buck input current = trapezoid pulse train (Iout during D, 0 otherwise); its harmonics are injected
at VIN_L (buck B) and VA_IN (buck A, through D3 linearised as its dynamic resistance) and the branch
currents are found by AC analysis per harmonic. RMS = sqrt(sum of harmonic rms^2)."""
import sys, subprocess, numpy as np
sys.path.insert(0, "..")
import importlib.util
spec = importlib.util.spec_from_file_location("f", "../filt.py")
src = open("../filt.py").read().split("print(\"parameters:\"")[0]
ns = {}
exec(src, ns)
P = ns["P"]; board = ns["board"]
def harm(I, D, n):  # Fourier amplitude (peak) of a rectangular pulse train, height I, duty D
    return 2 * I / (np.pi * n) * abs(np.sin(np.pi * n * D))
def branch(node, f):
    net = board("Vs in 0 DC 12") + f"""
Iac 0 {node} DC 0 AC 1
Ibias vain 0 DC {P['PA']/12:.3f}
Ibiasb vinl 0 DC {P['PB']/12:.3f}
.control
ac lin 1 {f} {f}
print mag(i(Vs)) mag(v(n4)/{P['ESR67']}) mag(v(n1)/{P['ESR1']}) mag((v(nb)-v(nb2))/{P['ESRcer']/2}) mag((v(na)-v(na2))/{P['ESRcer']/2})
.endc
.end
"""
    open("b.cir", "w").write(net)
    r = subprocess.run(["ngspice", "-b", "b.cir"], capture_output=True, text=True)
    out = {}
    for l in r.stdout.splitlines():
        if "=" in l and "mag(" in l:
            k, v = l.split("=")
            out[k.strip()] = float(v)
    v = list(out.values())                 # in print order: cable, C67, C1, buck B ceramics, buck A ceramics
    return [v[0], v[2], v[1], v[4], v[3]]   # -> cable, C1, C67, buck A ceramics, buck B ceramics
for vin in (12.0, 9.0, 18.0):
    fsw = 400e3
    IB, DB = 4.0, 5.22 / vin / 0.95
    IA, DA = 2.2, 3.37 / (vin - 0.45) / 0.93
    tot = np.zeros(5)
    for n in range(1, 16):
        f = n * fsw
        aB = harm(IB, DB, n) / np.sqrt(2); aA = harm(IA, DA, n) / np.sqrt(2)
        rB = np.array(branch("vinl", f)); rA = np.array(branch("vain", f))
        # buck A and B are not synchronised: add powers
        tot += (aB * rB) ** 2 + (aA * rA) ** 2
    cab, c1, c67, ca, cb = np.sqrt(tot)
    print(f"VIN {vin:.0f} V: ripple rms  C67 {c67:.3f} A | C1 {c1*1e3:.1f} mA | cable {cab*1e3:.2f} mA | "
          f"buck B ceramics {cb:.2f} A (2 parts) | buck A ceramics {ca:.2f} A (2 parts)")
