"""LTE module board - circuit definition (schematic v4).

Usage: python3 lte_design.py <output directory>
Writes a KiCad project (label-style schematic, KiCad 7 file format), a BOM and a net table.
"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schgen import Design, Part, libsym, boxsym, remapsym, write

REV = "v4"
DATE = "2026-12-05"
d = Design("lte-module", "LTE module board", REV, DATE)

# ------------------------------------------------------------ footprints
FP = dict(
    r="Resistor_SMD:R_0402_1005Metric", r0603="Resistor_SMD:R_0603_1608Metric", c="Capacitor_SMD:C_0402_1005Metric",
    c0603="Capacitor_SMD:C_0603_1608Metric", c0805="Capacitor_SMD:C_0805_2012Metric",
    c1206="Capacitor_SMD:C_1206_3216Metric", c1210="Capacitor_SMD:C_1210_3225Metric",
    c7343="Capacitor_Tantalum_SMD:CP_EIA-7343-31_Kemet-D", celec="Capacitor_SMD:CP_Elec_6.3x5.8",
    sot23="Package_TO_SOT_SMD:SOT-23", smb="Diode_SMD:D_SMB", sma="Diode_SMD:D_SMA",
    sod323="Diode_SMD:D_SOD-323", fuse="Fuse:Fuse_Littelfuse-NANO2-451_453",
    led="LED_SMD:LED_0603_1608Metric", tp="TestPoint:TestPoint_Pad_D1.0mm",
    hole="MountingHole:MountingHole_2.7mm_M2.5_Pad",
    sjo="Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
    sjb="Jumper:SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm",
    usbc="LTE:USB_C_Receptacle_Neltron_5077CR-16-SMC2", pfet="LTE:Toshiba_SOP-Advance-WF",
    efuse="LTE:Texas_RPW0010A_VQFN-HR-10_2x2mm", l7030="LTE:L_Murata_DFEG7030D", l4040="Inductor_SMD:L_Vishay_IHLP-4040",
    sim="LTE:nanoSIM_SameSky_NSIM-12-A", flash="Package_SON:Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm",
    pcie="Connector_PCBEdge:BUS_PCI_Express_Mini", lfilt="Inductor_SMD:L_Vishay_IHLP-4040",
    celec8="Capacitor_SMD:CP_Elec_8x10", r2512="Resistor_SMD:R_2512_6332Metric", cmc="LTE:L_CommonModeChoke_Murata_DLW21SN",
    hdr2="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", spacer="Mounting_Wuerth:Mounting_Wuerth_WA-SMSI-M2_H4mm_9774040243", r1206="Resistor_SMD:R_1206_3216Metric",
    wson12="LTE:Texas_DRR0012G_WSON-12-1EP_3x3mm_P0.5mm_EP1.3x2.5mm",
)
# pin types for the custom symbols (used by the ERC)
PI, PO, IN, OUT, BI, OC, PA = "power_in", "power_out", "input", "output", "bidirectional", "open_collector", "passive"

# ------------------------------------------------------------ symbols
S_R, S_C, S_CP, S_L = libsym("Device:R"), libsym("Device:C"), libsym("Device:C_Polarized"), libsym("Device:L")
S_F, S_LED = libsym("Device:Fuse"), libsym("Device:LED")
S_DZ, S_DS, S_DT = libsym("Device:D_Zener"), libsym("Device:D_Schottky"), libsym("Device:D_TVS")
S_Q = libsym("Transistor_FET:BSS138")
S_TP, S_H = libsym("Connector:TestPoint"), libsym("Mechanical:MountingHole_Pad")
S_SJO, S_SJB = libsym("Jumper:SolderJumper_2_Open"), libsym("Jumper:SolderJumper_2_Bridged")
S_SW = libsym("Switch:SW_Push")
S_USBC = libsym("Connector:USB_C_Receptacle_USB2.0_16P")
S_ESD4 = libsym("Power_Protection:TPD4E05U06DQA")

S_PFET = remapsym("XPH4R714MC", "Transistor_FET:BSS84", {"1": ["4"], "2": ["1", "2", "3"], "3": ["5", "6", "7", "8"]}, ref="Q")
S_LS = boxsym("TPS22965DSG", [(["1", "2"], "VIN", PI), ("4", "VBIAS", PI), ("3", "ON", IN)],
              [(["7", "8"], "VOUT", PO), ("6", "CT"), None], bottom=[(["5", "9"], "GND", PI)])
S_EF = boxsym("TPS259474LRPW", [("5", "IN", PI), ("1", "EN/UVLO", IN), ("2", "OVLO", IN), ("9", "ILM"), None],
              [("6", "OUT", PO), ("3", "PG", OC), ("4", "PGTH", IN), ("7", "DVDT"), ("10", "ITIMER")], bottom=[("8", "GND", PI)])
# LMR51450 WSON-12 (TI SLUSEP7 p.3 pin table): AGND (8) and PGND (pad 13) both go to GND, joined at the pad
S_BB = boxsym("LMR51450SDRR", [(["10", "11", "12"], "VIN", PI), ("9", "EN", IN), ("6", "RT"), None],
              [("4", "BOOT"), (["1", "2", "3"], "SW", PO), ("7", "FB", IN), ("5", "PG", OC)],
              bottom=[("8", "AGND", PI), ("13", "PGND", PI)], width=17.78)
S_USW = boxsym("TC7USB40MU", [("3", "D+"), ("5", "D-"), None, ("10", "S", IN), ("8", "~{OE}", IN)],
               [("1", "1D+"), ("7", "1D-"), ("2", "2D+"), ("6", "2D-"), ("9", "VCC", PI)], bottom=[("4", "GND", PI)])
S_SIMSW = boxsym("FSA2567MPX",
                 [("16", "VSIM"), ("4", "RST"), ("8", "CLK"), ("12", "DAT"), None, ("2", "Sel", IN), ("14", "VCC", PI), ("10", "NC")],
                 [("1", "1VSIM"), ("5", "1RST"), ("9", "1CLK"), ("13", "1DAT"), ("15", "2VSIM"), ("3", "2RST"), ("7", "2CLK"), ("11", "2DAT")],
                 bottom=[("6", "GND", PI), ("17", "EP")], width=20)
S_MUX = boxsym("SN74LVC2G157", [("1", "A", IN), ("2", "B", IN), None, ("6", "~{A}/B", IN), ("7", "~{G}", IN)],
               [("5", "Y", OUT), None, ("3", "~{Y}", OUT), None, ("8", "VCC", PI)], bottom=[("4", "GND", PI)])
S_BUF2 = boxsym("SN74LVC2G34", [("1", "1A", IN), ("3", "2A", IN)], [("6", "1Y", OUT), ("4", "2Y", OUT)],
                top=[("5", "VCC", PI)], bottom=[("2", "GND", PI)], width=14)
S_SMT = boxsym("SN74LVC1G17", [("2", "A", IN), ("1", "NC")], [("4", "Y", OUT), None],
               top=[("5", "VCC", PI)], bottom=[("3", "GND", PI)], width=14)
S_3157 = boxsym("TC7SB3157CFU", [("4", "A"), ("6", "S", IN), ("5", "VCC", PI)], [("3", "B1"), ("1", "B2"), None],
                bottom=[("2", "GND", PI)])
S_ESD5 = boxsym("DF5A6.8LJE", [("1", "K1"), ("3", "K2")], [("4", "K3"), ("5", "K4")], bottom=[("2", "A")], ref="D", width=12)
# Same Sky NSIM-12-A: contacts C1 C2 C3 C5 C6 C7, card detect CD (closes to C5/GND with a card in), shell SH
S_SIM = boxsym("NSIM-12-A", [("C1", "VCC"), ("C2", "RST"), ("C3", "CLK"), ("C7", "IO"), ("C6", "VPP")],
               [("CD", "CD"), None, None, None, None], bottom=[("C5", "GND"), ("SH", "SHELL")], ref="J", width=20)
S_FLASH = boxsym("W25Q16JVUXIQ", [("1", "~{CS}", IN), ("6", "CLK", IN), ("5", "DI(IO0)", BI), ("2", "DO(IO1)", BI),
                                  ("3", "IO2", BI), ("7", "IO3", BI)],
                 [("8", "VCC", PI), None, None, None, None, None], bottom=[(["4", "9"], "GND", PI)], width=20)
S_XTAL = libsym("Device:Crystal_GND24")
S_LATCH = boxsym("MM60-EZH059", [("MP", "MP")], [], ref="H", width=16)

_pcie_l = ["WAKE#", "COEX_UART_RX", "COEX_UART_TX", "RESERVED", "GND", "UART_RX", "UART_TX", "GND", "RI", "RESERVED",
           "GND", "UART_CTS", "UART_RTS", "GND", "GND", "DTR", "RESERVED", "GND", "GND", "VCC_3V3", "VCC_3V3", "GND",
           "PCM_CLK", "PCM_DOUT", "PCM_DIN", "PCM_SYNC"]
_pcie_r = ["VCC_3V3", "GND", "NC", "USIM_VDD", "USIM_DATA", "USIM_CLK", "USIM_RST", "RESERVED", "GND", "W_DISABLE#",
           "PERST#", "RESERVED", "GND", "NC", "I2C_SCL", "I2C_SDA", "GND", "USB_DM", "USB_DP", "GND", "LED_WWAN#",
           "USIM_PRESENCE", "RESERVED", "NC", "GND", "VCC_3V3"]
_pcie_t = {"VCC_3V3": PI, "GND": PI, "WAKE#": OC, "UART_RX": IN, "UART_TX": OUT, "UART_CTS": IN, "UART_RTS": OUT, "RI": OUT,
           "DTR": IN, "W_DISABLE#": IN, "PERST#": IN, "LED_WWAN#": OC, "USIM_VDD": PO, "USIM_DATA": BI, "USIM_CLK": OUT,
           "USIM_RST": OUT, "USIM_PRESENCE": IN, "USB_DM": BI, "USB_DP": BI}
S_PCIE = boxsym("MINI_PCIE_52", [(str(2 * i + 1), n, _pcie_t.get(n, PA)) for i, n in enumerate(_pcie_l)],
                [(str(2 * i + 2), n, _pcie_t.get(n, PA)) for i, n in enumerate(_pcie_r)], ref="J", width=36,
                bottom=[("MP", "MP")])

def conn(n, mp=True):
    return libsym(f"Connector_Generic_MountingPin:Conn_01x{n:02d}_MountingPin" if mp else f"Connector_Generic:Conn_01x{n:02d}")

# ------------------------------------------------------------ helpers
class Flow:
    """Grid of cells for small parts."""
    def __init__(self, sheet, x, y, cols=1, colw=68.58, rowh=8.89):
        self.sheet, self.x, self.y, self.cols, self.colw, self.rowh = sheet, x, y, cols, colw, rowh
        self.i = 0
    def cell(self):
        r, c = divmod(self.i, self.cols)
        self.i += 1
        return self.x + c * self.colw, self.y + r * self.rowh
    def bottom(self):
        return self.y + ((self.i + self.cols - 1) // self.cols) * self.rowh

CUR = {"sheet": None, "flow": None}

def use(sheet, flow=None):
    CUR["sheet"], CUR["flow"] = sheet, flow

def flow(x, y, cols=1, **kw):
    CUR["flow"] = Flow(CUR["sheet"], x, y, cols, **kw)
    return CUR["flow"]

def title(text, x, y, size=2.2):
    CUR["sheet"].texts.append((text, x, y, size, True))

def note(text, x, y, size=1.5):
    CUR["sheet"].texts.append((text, x, y, size, False))

def two(ref, value, sym, a, b, rot, fp, **kw):
    x, y = CUR["flow"].cell()
    return d.add(CUR["sheet"], Part(ref, value, sym, {"1": a, "2": b}, fp=fp, rot=rot, x=x, y=y, **kw))

_n = {"Q": 1}          # Q1 is the input P-FET
def auto(prefix):
    _n[prefix] = _n.get(prefix, 0) + 1
    return f"{prefix}{_n[prefix]}"

def R(value, a, b, **kw):  return two(auto("R"), value, S_R, a, b, 90, kw.pop("fp", FP["r"]), **kw)
def C(value, a, b, **kw):  return two(auto("C"), value, S_C, a, b, 90, kw.pop("fp", FP["c"]), **kw)
def CP(value, a, b, **kw): return two(auto("C"), value, S_CP, a, b, 90, kw.pop("fp", FP["c7343"]), **kw)
def L(value, a, b, **kw):  return two(auto("L"), value, S_L, a, b, 90, kw.pop("fp", ""), **kw)
def FUSE(value, a, b, **kw): return two(auto("F"), value, S_F, a, b, 90, FP["fuse"], **kw)
def DZ(value, k, a, **kw): return two(auto("D"), value, S_DZ, k, a, 0, kw.pop("fp", FP["sod323"]), **kw)
def DS(value, k, a, **kw): return two(auto("D"), value, S_DS, k, a, 0, kw.pop("fp", FP["sma"]), **kw)
def DT(value, k, a, **kw): return two(auto("D"), value, S_DT, k, a, 0, kw.pop("fp", FP["smb"]), **kw)
def LED(value, k, a, **kw): return two(auto("D"), value, S_LED, k, a, 0, FP["led"], **kw)
def SJ(a, b, bridged=False, **kw):
    return two(auto("JP"), "bridged" if bridged else "open", S_SJB if bridged else S_SJO, a, b, 0,
               FP["sjb"] if bridged else FP["sjo"], **kw)
def BTN(a, b, **kw): return two(auto("SW"), "B3U-1000P", S_SW, a, b, 0, "Button_Switch_SMD:SW_SPST_B3U-1000P", **kw)

def at(ref, value, sym, nets, x, y, fp="", **kw):
    return d.add(CUR["sheet"], Part(ref, value, sym, nets, fp=fp, x=x, y=y, **kw))

def Qn(gate, drain, x, y, **kw):
    return at(auto("Q"), "BSS138", S_Q, {"G": gate, "D": drain, "S": "GND"}, x, y, fp=FP["sot23"],
              mpn="BSS138 (onsemi) or equivalent, Vth <= 1.5 V", **kw)

def TP(net, x, y, label=""):
    return at(auto("TP"), label or net, S_TP, {"1": net}, x, y, fp=FP["tp"])

def HOLE(net, x, y, value="M2.5"):
    return at(auto("H"), value, S_H, {"1": net}, x, y, fp=FP["hole"])

# ============================================================ sheet 1: power
sh = d.sheet("power", "1 Power")
use(sh)
title("1. 電源入力（12V）: ヒューズ → 逆接続防止 FET → サージ吸収", 15, 18)
note("動作 9〜18V。SMBJ20A は 22.2V 以上で導通（制限電圧 最大 32.4V < 降圧 IC の絶対最大 38V）。24V 系は接続不可。", 15, 23)
at("J7", "B2P-VH", conn(2, mp=False), {"Pin_1": "VIN_RAW", "Pin_2": "GND"}, 45.72, 40.64,
   fp="Connector_JST:JST_VH_B2P-VH_1x02_P3.96mm_Vertical", mpn="JST B2P-VH", note="DC 12V in. Pin 1 = +, pin 2 = GND")
at("Q1", "XPH4R714MC", S_PFET, {"D": "VIN_F", "S": "VIN_P", "G": "Q1_G"}, 121.92, 40.64,
   fp=FP["pfet"], mpn="Toshiba XPH4R714MC (SOP Advance(WF) 5 x 6 mm)", note="P-ch -40 V / -60 A, 4.7 mOhm max at -10 V; reverse polarity protection")
flow(45.72, 68.58, cols=2)
FUSE("5A slow", "VIN_RAW", "VIN_F", mpn="Bel Fuse 0680L5000-01 (5 A slow, 6.10 x 2.54 mm) or Littelfuse 0454005.MR",
     note="ratings from distributor listings (maker sites refused automated access). 0452005.MRL is discontinued")
R("10k", "Q1_G", "GND", note="fast gate discharge (10k x Ciss 5.6 nF = 56 us) so that Q1 stays off at a reverse hot-plug")
DZ("12V", "VIN_P", "Q1_G", mpn="onsemi MM3Z12VT1G", note="limits Q1 Vgs (abs max -20 V)")
DZ("SMBJ20A", "VIN_P", "GND", fp=FP["smb"], mpn="SMBJ20A (unidirectional TVS, 600 W)", note="stand-off 20 V, clamp 32.4 V max")
CP("47u 35V", "VIN_P", "GND", fp=FP["celec"], mpn="Panasonic EEE-FP1V470AP (6.3 x 5.8 mm) or equivalent",
   note="damps hot-plug ringing. Size from distributor listings")
R("100k", "VIN_P", "ADC_VIN")
R("10k", "ADC_VIN", "GND")
C("100n", "ADC_VIN", "GND")
TP("VIN_P", 162.56, 40.64)
TP("GND", 175.26, 40.64)
TP("GND", 187.96, 40.64)
for _i, _n2 in enumerate(["GND", "VIN_P", "VA_IN", "+5V2", "+3V3"]):
    d.flag(sh, _n2, 200.66 + 5.08 * _i, 43.18)

title("2. 降圧B: 5.2V / 4A（Raspberry Pi 用）→ 逆流防止 → 40ピンの 5V", 15, 124)
note("DC 入力が約 8.2V 以上で自動オン（BB_EN）。P5V_OFF を High にすると切れる。出力が約 6V を超えると U3 が遮断する。", 15, 129)
at("U2", "LMR51450SDRR", S_BB,
   {"VIN": "VIN_L", "EN": "BB_EN", "RT": "BB_RT", "AGND": "GND", "PGND": "GND", "BOOT": "BB_BOOT", "SW": "BB_SW", "FB": "BB_FB", "PG": "P5V_OK"},
   60.96, 149.86, fp=FP["wson12"], mpn="TI LMR51450SDRRR (5 A, PFM + spread spectrum; WSON-12 3 x 3 mm)",
   note="replaces LMR33640ADDAR (Digi-Key Japan stock 0, next delivery 2027-07-08). RT 39.2k = 400 kHz (SLUSEP7 table 8-1)")
at("U3", "TPS259474LRPW", S_EF,
   {"IN": "+5V2", "EN/UVLO": "EF_EN", "OVLO": "EF_OV", "ILM": "EF_ILM", "ITIMER": "EF_TIM", "OUT": "+5V",
    "PG": "P5V_OK", "PGTH": "EF_PGTH", "DVDT": "EF_DVDT", "GND": "GND"}, 142.24, 149.86, fp=FP["efuse"], mpn="TI TPS259474LRPWR",
   note="reverse current blocking eFuse; circuit breaker, latch-off (reset by P5V_OFF: U2 off -> EN/UVLO low). Same RPW package as TPS259470A")
Qn("P5V_OFF", "BB_EN", 220.98, 152.4)
flow(45.72, 187.96, cols=3)
C("10u 50V", "VIN_L", "GND", fp=FP["c1210"])
C("10u 50V", "VIN_L", "GND", fp=FP["c1210"])
C("220n 50V", "VIN_L", "GND", fp=FP["c0603"])
R("100k", "VIN_L", "BB_EN")
R("18k", "BB_EN", "GND")
R("100k", "P5V_OFF", "GND")
C("33p 50V", "+5V2", "BB_FF", note="CFF, C0G; in series with RFF 1k (LMR51450 table 9-2: 100k / 33p / 1k)")
C("100n 25V", "BB_BOOT", "BB_SW", fp=FP["c0603"], note="16 V or more (LMR51450 9.2.2.6)")
L("6.8uH", "BB_SW", "+5V2", fp=FP["l4040"], mpn="Vishay IHLP4040DZER6R8M01 (10 x 10 x 4 mm)",
  note="Isat must be >= 9.6 A (LMR51450 high-side ISC max); 13.5 A from distributor listing. Ripple 1.1 A at 12 V, 1.4 A at 18 V")
R("100k", "+5V2", "BB_FB", note="1 %")
R("18.2k", "BB_FB", "GND", note="1 %; 5.20 V with VREF 0.8 V")
R("22k", "+5V2", "P5V_OK", note="pull-up of the open-drain PG of U2 and U3 (U3 PG abs max 6.5 V); 22k/33k gives 3.13 V")
for _ in range(4):
    C("22u 16V", "+5V2", "GND", fp=FP["c1210"], note="X7R 1210 (same as TI EVM SNVU664): less capacitance loss under DC bias")
R("100k", "+5V2", "EF_EN")
R("39k", "EF_EN", "GND")
R("100k", "+5V2", "EF_OV")
R("24.9k", "EF_OV", "GND", note="output cut above about 6.0 V")
R("620R", "EF_ILM", "GND", note="current limit about 5.4 A (3334 / R)")
C("2.2n 50V", "EF_DVDT", "GND", note="output slew about 0.9 V/ms. Rating >= VIN + 5 V (TPS25947 6.3)")
C("22u 16V", "+5V", "GND", fp=FP["c1210"], note="X7R 1210")
C("100n 25V", "+5V", "GND")
R("10k", "+5V", "ADC_5V")
R("10k", "ADC_5V", "GND")
C("100n", "ADC_5V", "GND")
TP("+5V", 190.5, 127.0)

title("3. 入力の足し合わせ → 降圧A: 3.3V / 3A（常時オン）→ モデムの電源スイッチ", 225, 18)
note("VA_IN = DC 入力・40ピンの 5V・PC 用 USB の 5V のうち最も高いもの。", 225, 23)
at("U1", "LMR33630ADDA", libsym("Regulator_Switching:LMR33630ADDA"),
   {"VIN": "VA_IN", "EN": "BA_EN", "VCC": "BA_VCC", "GND": "GND", "BOOT": "BA_BOOT", "SW": "BA_SW", "FB": "BA_FB", "PG": "BA_PG"},
   271.78, 43.18, fp=None, mpn="TI LMR33630ADDA (tube; same part as ADDAR, SNVSAN3F p.41)")
at("U4", "TPS22965DSG", S_LS, {"VIN": "+3V3", "VBIAS": "+3V3", "ON": "MDM_PWR_EN", "VOUT": "+3V3_LS", "CT": "LS_CT", "GND": "GND"},
   355.6, 43.18, fp="Package_SON:WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm", mpn="TI TPS22965DSGR",
   note="pin compatible with TPS22975 (SLVSBJ0F p.4); no thermal shutdown, VIN 0.8 V min")
flow(256.54, 78.74, cols=2, colw=76.2)
DS("MBRA340", "VA_IN", "VIN_L", mpn="onsemi MBRA340T3G or SS34")
DS("MBRA340", "VA_IN", "+5V", mpn="onsemi MBRA340T3G or SS34")
DS("MBRA340", "VA_IN", "VBUS_PCJ", mpn="onsemi MBRA340T3G or SS34")
SJ("VBUS_PC", "VBUS_PCJ", bridged=True, note="cut to disable power from the PC USB port")
C("10u 50V", "VA_IN", "GND", fp=FP["c1210"])
C("10u 50V", "VA_IN", "GND", fp=FP["c1210"])
C("220n 50V", "VA_IN", "GND", fp=FP["c0603"])
R("100k", "VA_IN", "BA_EN")
C("1u 25V", "BA_VCC", "GND", fp=FP["c0603"], note="16 V or more (LMR33630 9.2.2.8)")
C("100n 25V", "BA_BOOT", "BA_SW", fp=FP["c0603"], note="10 V or more")
L("4.7uH", "BA_SW", "+3V3", fp=FP["l7030"], mpn="Murata DFEG7030D-4R7M=P3 (7.0 x 6.6 x 3.0 mm)",
  note="Isat 4.2 A min / 5.6 A typ (Murata spec J(E)TE243C-9124-01); LMR33630 ILIMIT max 4.1 A")
R("100k", "+3V3", "BA_FB")
R("42.2k", "BA_FB", "GND", note="3.37 V (3.27-3.47 V): margin for the modem minimum 3.0 V at 2 A bursts")
for _ in range(4):
    C("22u 16V", "+3V3", "GND", fp=FP["c1206"])
R("10k", "+3V3", "MDM_PWR_EN", note="modem power is on by default")
C("4.7n 50V", "LS_CT", "GND", note="rise time about 5.5 ms at 3.3 V (TPS22965 table 1). Rating >= 25 V (TPS22965 9.3.1)")
R("10k", "+3V3_MDM", "ADC_3V3M")
R("10k", "ADC_3V3M", "GND")
C("100n", "ADC_3V3M", "GND")
R("1k", "+3V3", "LED_PWR_A")
LED("green", "GND", "LED_PWR_A", note="power")
TP("BA_PG", 312.42, 58.42, "BA_PG")
TP("+3V3", 327.66, 58.42)
TP("+3V3_MDM", 381.0, 58.42)
for i in range(4):
    HOLE("GND", 330.2 + i * 15.24, 238.76)
note("H1-H4: 基板の取付穴（⌀2.7、GND に接続）", 325, 228)

# ============================================================ sheet 2: modem + SIM
sh = d.sheet("modem", "2 Modem and SIM")
use(sh)
title("4. モデムソケット（mini PCIe 52ピン）", 15, 18)
note("ピン名は EC25 Series Mini PCIe Hardware Design V2.6 による。24番は標準で未接続（R の実装で 3.3V）。", 15, 23)
pc = {}
gnd = [4, 9, 15, 18, 21, 26, 27, 29, 34, 35, 37, 40, 43, 50]
for n in range(1, 53):
    pc[str(n)] = None
for n in gnd: pc[str(n)] = "GND"
for n in (2, 39, 41, 52): pc[str(n)] = "+3V3_MDM"
pc["MP"] = "GND"            # hold-down tabs of the socket (two pads "MP" in the KiCad footprint)
pc.update({"1": "MDM_WAKE#", "8": "USIM_VDD", "10": "USIM_DATA", "12": "USIM_CLK", "14": "USIM_RST",
           "44": "USIM_PRES", "11": "MDM_RXD", "13": "MDM_TXD", "23": "MDM_CTS", "25": "MDM_RTS", "17": "MDM_RI",
           "31": "MDM_DTR", "20": "MDM_WDIS#", "22": "MDM_PERST#", "42": "MDM_LED#", "36": "MDM_USB_DM",
           "38": "MDM_USB_DP", "24": "MDM_P24"})   # 6 (NC) and 16 (RESERVED) stay open, as Quectel asks
at("J1", "mini PCIe 52P", S_PCIE, pc, 71.12, 76.2, fp=FP["pcie"], mpn="JAE MM60-52B1-E1-R650 (candidate)",
   note="land pattern: KiCad library (PCI Express Mini Card spec rev 1.2). Maker drawing not obtained")
flow(45.72, 129.54, cols=2)
CP("330u 6.3V", "+3V3_MDM", "GND", mpn="KEMET T520D337M006ATE015 (polymer tantalum, ESR 15 mOhm)")
CP("330u 6.3V", "+3V3_MDM", "GND", mpn="KEMET T520D337M006ATE015 (polymer tantalum, ESR 15 mOhm)")
C("22u 16V", "+3V3_MDM", "GND", fp=FP["c1206"])
C("100n", "+3V3_MDM", "GND")
C("33p", "+3V3_MDM", "GND")
C("10p", "+3V3_MDM", "GND")
R("0R", "MDM_P24", "+3V3_MDM", dnp=True, note="fit only for cards that need 3.3 V on pin 24")
R("10k", "+3V3", "MDM_WAKE#", note="10k: stays high against the RP2040 reset pull-down (50-80k)")
R("470R", "+3V3_MDM", "LED_NET_A")
LED("green", "MDM_LED#", "LED_NET_A", note="network status (LED_WWAN#)")
R("100k", "+3V3_MDM", "MDM_LED#")
R("100k", "RST_REQ", "GND")
R("100k", "WDIS_REQ", "GND")
R("100k", "DTR_REQ", "GND")
R("100k", "SIMPRES_REQ", "GND")
auto("TP")      # TP8 is now on the power sheet (+5V2)
auto("TP")      # TP9 is now on the power sheet (VA_IN)
TP("MDM_PERST#", 50.8, 205.74, "PERST#")
TP("MDM_WDIS#", 66.04, 205.74, "W_DIS#")
for _h, _x in (("H5", 106.68), ("H6", 121.92)):
    at(_h, "M2 spacer", S_H, {"1": "GND"}, _x, 208.28, fp=FP["spacer"],
       mpn="Wurth 9774040243R (WA-SMSI, M2, height 4.0 mm)",
       note="card fixing at the two card holes (M2 screw). Card underside is about 3.75-4.15 mm above the board (Molex SD-67910-004 / JAE NT4, from search summaries, drawings not seen): confirm on the socket before ordering")
note("制御線はトランジスタで Low に引く（マイコンの端子は直接つながない）", 15, 243)
Qn("RST_REQ", "MDM_PERST#", 40.64, 264.16)
Qn("WDIS_REQ", "MDM_WDIS#", 83.82, 264.16)
Qn("DTR_REQ", "MDM_DTR", 127.0, 264.16)
Qn("SIMPRES_REQ", "USIM_PRES", 170.18, 264.16)

title("5. SIM の切替（Sel = Low で SIM1）", 190, 18)
at("U5", "FSA2567MPX", S_SIMSW,
   {"VSIM": "USIM_VDD", "RST": "USIM_RST", "CLK": "USIM_CLK", "DAT": "USIM_DATA", "Sel": "SIM_SEL", "VCC": "+3V3", "NC": None,
    "1VSIM": "SIM1_VDD", "1RST": "SIM1_RST", "1CLK": "SIM1_CLK", "1DAT": "SIM1_DAT",
    "2VSIM": "SIM2_VDD", "2RST": "SIM2_RST", "2CLK": "SIM2_CLK", "2DAT": "SIM2_DAT", "GND": "GND", "EP": None},
   246.38, 45.72, fp="Package_DFN_QFN:QFN-16-1EP_3x3mm_P0.5mm_EP1.9x1.9mm", mpn="onsemi FSA2567MPX",
   note="exposed pad is not connected to GND inside (datasheet); land pattern to be checked")
flow(325.12, 33.02, cols=1)
C("100n", "+3V3", "GND")
R("100k", "SIM_SEL", "GND", note="SIM1 by default")
R("15k", "USIM_VDD", "USIM_DATA", note="per Quectel reference design")
for k, (jx, jy) in zip((1, 2), ((246.38, 104.14), (246.38, 198.12))):
    s = f"SIM{k}"
    title(f"SIM{k} ソケット（nanoSIM）", 190, jy - 24, 1.9)
    at(f"J{k + 1}", "nanoSIM", S_SIM, {"VCC": f"{s}_VDD", "RST": f"{s}_RST_C", "CLK": f"{s}_CLK_C", "IO": f"{s}_DAT_C",
                                      "VPP": None, "CD": f"{s}_CD", "GND": "GND", "SHELL": "GND"},
       jx, jy, fp=FP["sim"], mpn="Same Sky NSIM-12-A", note="push-push, card detect closes to GND when a card is in")
    at(f"D{20 + k}", "DF5A6.8LJE", S_ESD5, {"K1": f"{s}_VDD", "K2": f"{s}_RST_C", "K3": f"{s}_CLK_C", "K4": f"{s}_DAT_C", "A": "GND"},
       jx + 71.12, jy, fp="Package_TO_SOT_SMD:SOT-553", mpn="Toshiba DF5A6.8LJE")
    flow(215.9, jy + 30.48, cols=3, colw=66.04)
    R("0R", f"{s}_RST", f"{s}_RST_C", note="0 to 22 ohm")
    R("0R", f"{s}_CLK", f"{s}_CLK_C", note="0 to 22 ohm")
    R("0R", f"{s}_DAT", f"{s}_DAT_C", note="0 to 22 ohm")
    C("33p", f"{s}_RST_C", "GND")
    C("33p", f"{s}_CLK_C", "GND")
    C("33p", f"{s}_DAT_C", "GND")
    C("100n", f"{s}_VDD", "GND")
    R("10k", "+3V3", f"{s}_CD", note="10k: stays high against the RP2040 reset pull-down")

# ============================================================ sheet 3: USB
sh = d.sheet("usb", "3 USB")
use(sh)
title("6. USB の口（3つ）と切替", 15, 18)
note("USB_MODE = Low: PC ↔ モデム（USB 直結）。High: モデム ↔ Raspberry Pi の USB-A、PC ↔ Raspberry Pi の USB-C（LAN 併用）。", 15, 23)
note("USB_MODE はケーブルB の 5V（VBUS_PIA）で自動的に High になる。USB_FORCE = High で USB 直結に固定。", 15, 27.5)
def usbc(ref, x, y, tag, vbus, mpn_note):
    at(ref, "USB-C 16P", S_USBC, {"SHIELD": "GND", "GND": "GND", "VBUS": vbus, "CC1": f"{tag}_CC1", "CC2": f"{tag}_CC2",
                                  "D+": f"{tag}_DPC", "D-": f"{tag}_DMC", "SBU1": None, "SBU2": None},
       x, y, fp=FP["usbc"], mpn="Neltron 5077CR-16-SMC2-BK-TR", note=mpn_note)
def esd(ref, x, y, tag, cc_first=False):
    # the four channels are the same (TI SLVSBO7O table 4-2, 5.4: any channel to any channel 0.07 pF max).
    # cc_first (v5, U11): CC1 on pin 1 and D+ on pin 4, in the order of the USB-C pins (CC1, D-, D+, ..., CC2), so that
    # on the board the CC1 line is not shut in between the D+/D- lines and CC2 next to the receptacle.
    m = ({"D1+": f"{tag}_CC1", "D1-": f"{tag}_DMC", "D2+": f"{tag}_DPC", "D2-": f"{tag}_CC2"} if cc_first else
         {"D1+": f"{tag}_DPC", "D1-": f"{tag}_DMC", "D2+": f"{tag}_CC1", "D2-": f"{tag}_CC2"})
    at(ref, "TPD4E05U06DQA", S_ESD4, dict(m, GND="GND", NC=None), x, y, fp=None, mpn="TI TPD4E05U06DQAR")
note("J4: PC 用（基板の外に出す）", 20, 40, 1.8)
usbc("J4", 45.72, 73.66, "USBPC", "VBUS_PC", "PC port.")
esd("U10", 124.46, 60.96, "USBPC")
note("J5: Raspberry Pi の USB-A 行き（ケーブルB）", 20, 122, 1.8)
usbc("J5", 45.72, 154.94, "USBPIA", "VBUS_PIA", "to Raspberry Pi USB-A (cable B). VBUS is sense only.")
esd("U11", 124.46, 142.24, "USBPIA", cc_first=True)
note("J6: Raspberry Pi の USB-C 行き（ケーブルA）", 20, 203, 1.8)
usbc("J6", 45.72, 236.22, "USBPIC", "VBUS_PIC", "to Raspberry Pi USB-C (cable A). VBUS not connected.")
esd("U12", 124.46, 223.52, "USBPIC")
TP("VBUS_PIC", 96.52, 251.46, "VBUS_PIC")

title("USB 切替 1: モデムの行き先", 190, 40, 1.9)
at("U6", "TC7USB40MU", S_USW, {"D+": "MDM_USB_DP", "D-": "MDM_USB_DM", "S": "USB_MODE", "~{OE}": "GND",
                               "1D+": "USBPC_DP", "1D-": "USBPC_DM", "2D+": "USBPIA_DP", "2D-": "USBPIA_DM",
                               "VCC": "+3V3", "GND": "GND"},
   246.38, 60.96, fp="Package_DFN_QFN:UQFN-10_1.4x1.8mm_P0.4mm", mpn="Toshiba TC7USB40MU", note="S=L: D=1D, S=H: D=2D")
title("USB 切替 2: PC 用の口 ↔ Raspberry Pi の USB-C（LAN 併用のときだけ通す）", 190, 100, 1.9)
at("U7", "TC7USB40MU", S_USW, {"D+": "USBPC_DP", "D-": "USBPC_DM", "S": "GND", "~{OE}": "USB_MODE_N",
                               "1D+": "USBPIC_DP", "1D-": "USBPIC_DM", "2D+": None, "2D-": None,
                               "VCC": "+3V3", "GND": "GND"},
   246.38, 121.92, fp="Package_DFN_QFN:UQFN-10_1.4x1.8mm_P0.4mm", mpn="Toshiba TC7USB40MU", note="OE#=H: off")
Qn("USB_FORCE", "USB_MODE_RC", 325.12, 66.04)
Qn("USB_MODE", "USB_MODE_N", 370.84, 66.04)
flow(215.9, 162.56, cols=3, colw=66.04)
C("100n", "+3V3", "GND")
C("100n", "+3V3", "GND")
R("10k", "VBUS_PIA", "USB_MODE_RC")
R("15k", "USB_MODE_RC", "GND")
C("100n", "USB_MODE_RC", "GND")
R("10k", "+3V3", "USB_MODE_N")
R("100k", "USB_FORCE", "GND")
R("10k", "USB_MODE", "USB_MODE_SNS", note="to MCU")
R("5.1k", "USBPC_CC1", "GND")
R("5.1k", "USBPC_CC2", "GND")
R("5.1k", "USBPIA_CC1", "GND")
R("5.1k", "USBPIA_CC2", "GND")
R("5.1k", "USBPIC_CC1", "GND", dnp=True, note="decide after the Raspberry Pi test")
R("5.1k", "USBPIC_CC2", "GND", dnp=True, note="decide after the Raspberry Pi test")
C("1u 25V", "VBUS_PC", "GND", fp=FP["c0603"])
R("10k", "VBUS_PC", "VBUS_PC_SNS")
R("15k", "VBUS_PC_SNS", "GND")
C("100n", "VBUS_PC_SNS", "GND")

# ============================================================ sheet 4: host interface
sh = d.sheet("host", "4 Host interface")
use(sh)
title("7. UART の切替と相手マイコン用コネクタ（J8）", 15, 18)
note("UART_SEL = Low: 相手マイコン（J8 または 40ピン）がモデムへ送信。High: 監視マイコンが送信。モデムの送信は両方に配る。", 15, 23)
note("モデムへ入る 3 本（RXD・CTS・DTR）は、モデムの電源（+3V3_MDM）で動くバッファを通す。電源を切っている間は相手からの電流が流れ込まない。", 15, 27.5)
at("U8", "SN74LVC2G157", S_MUX, {"A": "HOST_TXD", "B": "MCU_TXD_R", "~{A}/B": "UART_SEL", "~{G}": "GND", "Y": "MDM_RXD_SW",
                                 "~{Y}": None, "VCC": "+3V3_MDM", "GND": "GND"},
   60.96, 43.18, fp="Package_SO:VSSOP-8_2.3x2mm_P0.5mm", mpn="TI SN74LVC2G157DCUR",
   note="A/B=L: Y=A (host), H: Y=B (MCU). Powered from the modem rail; inputs are cut off when the rail is off (Ioff)")
at("J8", "BM08B-GHS-TBT", conn(8), {"Pin_1": "GND", "Pin_2": "J8_TXD", "Pin_3": "J8_RXD", "Pin_4": "J8_RTS", "Pin_5": "J8_CTS",
                                    "Pin_6": "J8_RI", "Pin_7": "J8_DTR", "Pin_8": "J8_3V3", "MountPin": "GND"},
   152.4, 45.72, fp="Connector_JST:JST_GH_BM08B-GHS-TBT_1x08-1MP_P1.25mm_Vertical", mpn="JST BM08B-GHS-TBT",
   note="1 GND, 2 TXD(out), 3 RXD(in), 4 RTS(out), 5 CTS(in), 6 RI(out), 7 DTR(in), 8 3.3V ref")
at("D23", "DF5A6.8LJE", S_ESD5, {"K1": "J8_TXD", "K2": "J8_RXD", "K3": "J8_RTS", "K4": "J8_CTS", "A": "GND"},
   213.36, 40.64, fp="Package_TO_SOT_SMD:SOT-553", mpn="Toshiba DF5A6.8LJE")
at("D24", "DF5A6.8LJE", S_ESD5, {"K1": "J8_RI", "K2": "J8_DTR", "K3": "J8_3V3", "K4": "PI_INT#", "A": "GND"},
   213.36, 73.66, fp="Package_TO_SOT_SMD:SOT-553", mpn="Toshiba DF5A6.8LJE")
flow(45.72, 96.52, cols=3)
C("100n", "+3V3_MDM", "GND")
R("100k", "UART_SEL", "GND", note="host by default")
R("1k", "MDM_RXD_SW", "MDM_RXD")
R("100k", "+3V3_MDM", "HOST_TXD", note="idle high when no host is connected")
R("100R", "MCU_TXD", "MCU_TXD_R")
R("100R", "J8_RXD", "HOST_TXD")
R("1k", "MDM_TXD", "J8_TXD", note="1k: limits the current into a host that is switched off")
R("1k", "MDM_TXD", "MCU_RXD")
R("1k", "MDM_RTS", "J8_RTS")
R("1k", "CTS_B", "MDM_CTS")
R("100k", "J8_CTS", "GND", note="CTS low (host ready) when no host is connected")
R("1k", "MDM_RI", "J8_RI")
R("1k", "MDM_RI", "MCU_RI")
R("1k", "DTR_B", "MDM_DTR")
R("220R", "+3V3", "J8_3V3", note="3.3 V reference, small current only. 220R keeps a short to GND at 50 mW (0402 rating 63 mW)")
R("100k", "MDM_LED#", "MCU_LED_IN")
TP("MDM_TXD", 259.08, 40.64, "MDM_TXD")
TP("MDM_RXD", 271.78, 40.64, "MDM_RXD")

title("8. 40ピンヘッダー（J11）・I2C（J9）・識別用 EEPROM（未実装）", 15, 158)
note("8番・10番ピン（UART）は、はんだジャンパー JP2・JP3 をつないだときだけモデムにつながる（標準は開放）。", 15, 163)
hp = {f"Pin_{n}": None for n in range(1, 41)}
for n in (6, 9, 14, 20, 25, 30, 34, 39): hp[f"Pin_{n}"] = "GND"
hp.update({"Pin_2": "+5V", "Pin_4": "+5V", "Pin_3": "I2C_SDA", "Pin_5": "I2C_SCL", "Pin_7": "PI_INT#",
           "Pin_8": "PI_TXD", "Pin_10": "PI_RXD", "Pin_27": "ID_SD", "Pin_28": "ID_SC", "Pin_1": "+3V3_PI"})
at("J11", "2x20 socket", libsym("Connector_Generic:Conn_02x20_Odd_Even"), hp, 60.96, 215.9,
   fp="Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical",
   mpn="4UCON 12313 (SparkFun PRT-14017): 2x20 socket, 13.5 mm tall", note="mounted on the bottom side; gives 16 mm board spacing")
at("J9", "BM04B-SRSS-TB", conn(4), {"Pin_1": "GND", "Pin_2": "J9_3V3", "Pin_3": "I2C_SDA", "Pin_4": "I2C_SCL", "MountPin": "GND"},
   152.4, 190.5, fp="Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical", mpn="JST BM04B-SRSS-TB",
   note="Qwiic order: GND, 3.3V, SDA, SCL")
at("U13", "24LC32", libsym("Memory_EEPROM:24LC32"), {"A0": "GND", "A1": "GND", "A2": "GND", "GND": "GND", "SDA": "ID_SD",
                                                     "SCL": "ID_SC", "WP": "ID_WP", "VCC": "+3V3_PI"},
   223.52, 215.9, fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", mpn="onsemi CAT24C32 (the part the HAT+ specification recommends)", dnp=True, note="HAT+ ID EEPROM, pads only")
Qn("INT_REQ", "PI_INT#", 299.72, 195.58)
flow(119.38, 238.76, cols=4, colw=71.12)
SJ("PI_TXD", "J8_RXD", note="close to let the Raspberry Pi send to the modem")
SJ("J8_TXD", "PI_RXD", note="close to let the Raspberry Pi receive from the modem")
R("10k", "+3V3", "I2C_SDA")
R("10k", "+3V3", "I2C_SCL")
R("0R", "+3V3", "J9_3V3", dnp=True, note="fit to supply 3.3 V to J9")
R("100k", "INT_REQ", "GND")
R("3.9k", "+3V3_PI", "ID_SD", dnp=True)
R("3.9k", "+3V3_PI", "ID_SC", dnp=True)
R("1k", "+3V3_PI", "ID_WP", dnp=True)
C("100n", "+3V3_PI", "GND", dnp=True)
TP("ID_WP", 259.08, 215.9, "ID_WP")
d.flag(sh, "+3V3_PI", 276.86, 213.36)

# ============================================================ sheet 5: MCU
sh = d.sheet("mcu", "5 Supervisor MCU")
use(sh)
title("9. 監視マイコン（RP2040）", 15, 18)
note("外付け部品は Hardware design with RP2040 の最小構成に合わせた。書き込みは J10（SWD）。USB と BOOTSEL はパッドのみ。", 15, 23)
mc = {"IOVDD": "+3V3", "DVDD": "+1V1", "VREG_VOUT": "+1V1", "VREG_IN": "+3V3", "USB_VDD": "+3V3", "ADC_AVDD": "+3V3",
      "GND": "GND", "TESTEN": "GND", "XIN": "XIN", "XOUT": "XOUT", "SWCLK": "SWCLK", "SWD": "SWDIO", "RUN": "RUN",
      "USB_DP": "MCU_USB_DP", "USB_DM": "MCU_USB_DM", "QSPI_SS": "QSPI_SS", "QSPI_SD0": "QSPI_SD0", "QSPI_SD1": "QSPI_SD1",
      "QSPI_SD2": "QSPI_SD2", "QSPI_SD3": "QSPI_SD3", "QSPI_SCLK": "QSPI_SCLK"}
gp = ["MCU_TXD", "MCU_RXD", "I2C_SDA", "I2C_SCL", "UART_SEL", "MDM_PWR_EN", "RST_REQ", "WDIS_REQ", "DTR_REQ", "MCU_RI",
      "MDM_WAKE#", "MCU_LED_IN", "SIM_SEL", "SIMPRES_REQ", "SIM1_CD", "SIM2_CD", "USB_FORCE", "P5V_OK", "P5V_OFF",
      "USB_MODE_SNS", "VBUS_PC_SNS", "INT_REQ", "LED_STAT", "LED_SIM2", "BTN", "LED_ACT"]
for i, n in enumerate(gp): mc[f"GPIO{i}"] = n
mc.update({"GPIO26_ADC0": "ADC_VIN", "GPIO27_ADC1": "ADC_3V3M", "GPIO28_ADC2": "ADC_5V", "GPIO29_ADC3": "GP29"})
at("U9", "RP2040", libsym("MCU_RaspberryPi:RP2040"), mc, 106.68, 109.22, fp=None, mpn="Raspberry Pi RP2040")
at("U14", "W25Q16JVUXIQ", S_FLASH, {"~{CS}": "QSPI_SS", "CLK": "QSPI_SCLK", "DI(IO0)": "QSPI_SD0", "DO(IO1)": "QSPI_SD1",
                                    "IO2": "QSPI_SD2", "IO3": "QSPI_SD3", "VCC": "+3V3", "GND": "GND"},
   223.52, 50.8, fp=FP["flash"], mpn="Winbond W25Q16JVUXIQ", note="2 MB QSPI flash (same part as Raspberry Pi Pico)")
at("Y1", "12MHz", S_XTAL, {"1": "XIN", "3": "XOUT_X", "2": "GND", "4": "GND"}, 223.52, 99.06,
   fp="Crystal:Crystal_SMD_Abracon_ABM8G-4Pin_3.2x2.5mm", mpn="Abracon ABM8-272-T3")
at("J10", "BM03B-SRSS-TB", conn(3), {"Pin_1": "SWCLK_J", "Pin_2": "GND", "Pin_3": "SWDIO_J", "MountPin": "GND"},
   299.72, 48.26, fp="Connector_JST:JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical", mpn="JST BM03B-SRSS-TB",
   note="Raspberry Pi 3-pin debug connector (RP-003139-SP-4): 1 SC (SWCLK), 2 GND, 3 SD (SWDIO)")
flow(215.9, 132.08, cols=3, colw=66.04)
R("10k", "+3V3", "QSPI_SS")
R("1k", "QSPI_SS", "BOOTSEL")
R("100R", "SWCLK", "SWCLK_J", note="source termination per the debug connector specification; place at the RP2040")
R("100R", "SWDIO", "SWDIO_J", note="source termination per the debug connector specification; place at the RP2040")
C("100n", "+3V3", "GND", note="flash")
R("1k", "XOUT", "XOUT_X")
C("15p", "XIN", "GND")
C("15p", "XOUT_X", "GND")
R("27R", "MCU_USB_DP", "MCU_USB_DP_R")
R("27R", "MCU_USB_DM", "MCU_USB_DM_R")
C("1u", "+3V3", "GND", fp=FP["c0603"], note="VREG_IN")
C("1u", "+1V1", "GND", fp=FP["c0603"], note="VREG_VOUT")
C("100n", "+1V1", "GND", note="DVDD")
C("100n", "+1V1", "GND", note="DVDD")
for k in range(8):
    C("100n", "+3V3", "GND", note="IOVDD x6, USB_VDD, ADC_AVDD")
R("1k", "LED_STAT", "LED_STAT_A")
LED("green", "GND", "LED_STAT_A", note="status")
R("1k", "LED_SIM2", "LED_SIM2_A")
LED("yellow", "GND", "LED_SIM2_A", note="SIM2 selected")
R("1k", "LED_ACT", "LED_ACT_A")
LED("green", "GND", "LED_ACT_A", note="MCU alive")
R("10k", "+3V3", "BTN")
BTN("BTN", "GND")
TP("BOOTSEL", 335.28, 43.18, "BOOTSEL")
TP("GND", 347.98, 43.18)
TP("RUN", 360.68, 43.18, "RUN")
TP("MCU_USB_DP_R", 335.28, 76.2, "USB_DP")
TP("MCU_USB_DM_R", 347.98, 76.2, "USB_DM")
TP("GP29", 360.68, 76.2, "GP29")

# ------------------------------------------------------------ additions of v3 (review results)
_sheet = {x.name: x for x in d.sheets}
use(_sheet["power"]); flow(300, 150, cols=1)
R("33k", "P5V_OK", "GND", note="lower half of the P5V_OK divider")
R("1k", "+5V", "GND", note="bleeder: leakage of D4 must not lift +5V when no Raspberry Pi is fitted")
C("47p", "+3V3", "BA_FB", dnp=True, note="feed-forward capacitor pad (LMR33630 9.2.2.9); fit only if the load-step test asks for it")
at("TP8", "+5V2", S_TP, {"1": "+5V2"}, 300, 200, fp=FP["tp"])
at("TP9", "VA_IN", S_TP, {"1": "VA_IN"}, 310, 200, fp=FP["tp"])
TP("P5V_OK", 320, 200, "P5V_OK")
use(_sheet["usb"]); flow(300, 200, cols=1)
R("470R", "VBUS_PC", "GND", fp=FP["r0603"], note="bleeder: leakage of D5 must not look like a connected PC. 59 mW at 5.25 V")
at("U16", "SN74LVC1G17", S_SMT, {"A": "USB_MODE_RC", "Y": "USB_MODE", "NC": None, "VCC": "+3V3", "GND": "GND"}, 320, 220,
   fp="Package_TO_SOT_SMD:SOT-353_SC-70-5", mpn="TI SN74LVC1G17DCKR",
   note="Schmitt buffer: the RC-filtered mode signal is slow (0.6 ms); TC7USB40MU asks for 10 ns/V or faster")
C("100n", "+3V3", "GND")
use(_sheet["host"]); flow(300, 100, cols=1)
at("U15", "SN74LVC2G34", S_BUF2, {"1A": "J8_CTS", "1Y": "CTS_B", "2A": "J8_DTR", "2Y": "DTR_B", "VCC": "+3V3_MDM", "GND": "GND"},
   320, 120, fp="Package_TO_SOT_SMD:SOT-363_SC-70-6", mpn="TI SN74LVC2G34DCKR",
   note="buffers CTS and DTR into the modem; powered from the modem rail (Ioff)")
C("100n", "+3V3_MDM", "GND")
R("100k", "+3V3_MDM", "J8_DTR", note="DTR high when no host is connected (same as the modem default)")
use(_sheet["mcu"]); flow(300, 100, cols=1)
R("10k", "+3V3", "RUN", note="external pull-up on RUN (next to an LTE transmitter)")

# ------------------------------------------------------------ additions of v4 (noise study, board v2)
# common-mode choke Murata DLW21SN: lines (1)-(2) and (4)-(3) (data sheet DLW21SN670SQ2 p.3 equivalent circuit; pad positions p.1)
CMC_PIN = {"DM_C": "1", "DM": "2", "DP_C": "4", "DP": "3"}
S_CMC = boxsym("CMC_USB", [(CMC_PIN["DM_C"], "1"), None, (CMC_PIN["DP_C"], "2")],
               [(CMC_PIN["DM"], "1'"), None, (CMC_PIN["DP"], "2'")], ref="FL", width=10.16)
use(_sheet["power"]); flow(300, 230, cols=1)
L("2.2uH", "VIN_P", "VIN_L", fp=FP["lfilt"], mpn="Vishay IHLP4040DZER2R2M01 (2.2 uH, Isat 25.6 A, DCR max 9 mOhm: distributor listing)", note="input filter: keeps the buck switching noise off the 12 V cable")
CP("220u 35V", "VIN_L", "GND", fp=FP["celec8"], mpn="Panasonic EEE-FK1V221P (FK F case 8 x 10.2 mm; 0.16 ohm and 600 mA rms at 100 kHz: FK data sheet p.4)",
   note="damping of the input filter: aluminium electrolytic, ESR about 0.1-0.5 ohm (not polymer)")
R("0R", "+3V3_LS", "+3V3_MDM", fp=FP["r1206"], mpn="KOA RK73Z2BTTD (2 A, 50 mOhm max)",
  note="modem supply test jumper, one of two in parallel: remove both to feed the modem from J12")
R("0R", "+3V3_LS", "+3V3_MDM", fp=FP["r1206"], mpn="KOA RK73Z2BTTD (2 A, 50 mOhm max)",
  note="modem supply test jumper, parallel to the one above (EC25-J LTE transmit max 1.07 A)")
d.flag(_sheet["power"], "VIN_L", 300, 250)
d.flag(_sheet["power"], "+3V3_MDM", 310, 250)   # the modem rail is now fed through the test jumper (passive)
use(_sheet["modem"]); flow(300, 230, cols=1)
C("22u 16V", "+3V3_MDM", "GND", fp=FP["c1206"], note="next to J1 pins 39/41/52")
C("100n", "+3V3_MDM", "GND", note="next to J1 pins 39/41/52")
C("33p", "+3V3_MDM", "GND", note="next to J1 pins 39/41/52")
C("10p", "+3V3_MDM", "GND", note="next to J1 pins 39/41/52")
at("J12", "EXT 3V3", conn(2, mp=False), {"Pin_1": "+3V3_MDM", "Pin_2": "GND"}, 300, 260, fp=FP["hdr2"], dnp=True,
   note="test only: external 3.3 V for the modem (remove the 0R test jumper first)")
use(_sheet["usb"]); flow(300, 240, cols=1)
for _k, _tag in enumerate(("USBPC", "USBPIA", "USBPIC")):
    at(f"FL{_k + 1}", "67R@100MHz", S_CMC, {CMC_PIN["DM_C"]: f"{_tag}_DMC", CMC_PIN["DM"]: f"{_tag}_DM",
                                         CMC_PIN["DP_C"]: f"{_tag}_DPC", CMC_PIN["DP"]: f"{_tag}_DP"},
       300, 250 + 10 * _k, fp=FP["cmc"], mpn="Murata DLW21SN670SQ2L (or DLW21SN900SQ2L)", note="USB 2.0 common-mode choke (cable side of the board)")
# U2 = LMR51450 and U3 = TPS259474L (domestic stock): parts the new ICs need (added last so that no other reference changes)
use(_sheet["power"]); flow(330, 150, cols=1)
R("39.2k", "BB_RT", "GND", note="1 %; 400 kHz (LMR51450 table 8-1)")
R("1k", "BB_FF", "BB_FB", note="RFF in series with CFF (LMR51450 table 9-2)")
R("100k", "+5V", "EF_PGTH", note="1 %; U3 PG high above 4.53 V, low below 4.12 V (VPGTH 1.20 / 1.09 V)")
R("36k", "EF_PGTH", "GND", note="1 %")
C("10n 25V", "EF_TIM", "GND", note="overcurrent blanking about 8 ms (1.51 V x 10 nF / 1.8 uA, TPS25947 eq. 6); fast trip at 2 x ILIM is not delayed")

d.root_texts = [
    ("LTE モジュール基板 回路図 " + REV, 30, 24, 3.0, True),
    ("電源 12V（9〜18V）。Raspberry Pi の拡張基板（HAT+）外形。モデムは mini PCIe カード。", 30, 31, 1.6, False),
    ("図の読み方", 30, 122, 2.0, True),
    ("・接続は線で描いている。離れた場所や他のシートへは、同じ名前のラベルでつなぐ（枠付きのラベル = 複数のシートにまたがる信号）。", 30, 129, 1.5, False),
    ("・青い × = どこにもつながないピン。赤い × が重なった部品 = 実装しない部品（パッドだけ用意）。PWR_FLAG は検査用の印で、部品ではない。", 30, 135, 1.5, False),
    ("・1 電源: 入力保護、降圧 2 系統、逆流防止、モデムの電源スイッチ　2 モデム: mini PCIe ソケット、SIM 2 枚の切替　3 USB: 口 3 つと切替", 30, 141, 1.5, False),
    ("　4 ホスト接続: UART の切替、相手マイコン用コネクタ、40 ピン、I2C　5 監視マイコン: RP2040 とその周辺", 30, 147, 1.5, False),
    ("・部品の値と品番は試作前の案。LTE: で始まるシンボルとフットプリントは、この基板用に作ったもの（LTE.kicad_sym、LTE.pretty）。", 30, 153, 1.5, False),
    ("・検査: 回路の定義と、KiCad がこの図から読み取った接続を全ピンで照合して一致。KiCad の電気的ルール検査（ERC）は指摘 0 件。", 30, 159, 1.5, False),
    ("v4 で変えたこと", 30, 166, 1.8, True),
    ("・ノイズ対策: 12V 入力のフィルター（L3・C67）、USB のコモンモードチョーク（FL1〜FL3）、", 30, 171, 1.3, False),
    ("　J1 の 39・41・52 番ピン側のモデム電源コンデンサ（C68〜C71）。", 30, 175.5, 1.3, False),
    ("・試験用: モデム電源の 0Ω（R93・R94、2 個並列）を外すと、J12 から外部の 3.3V でモデムだけを動かせる。", 30, 180, 1.3, False),
    ("・国内在庫に合わせた電源 IC: U2 = LMR51450（降圧 5.2V、400kHz）、U3 = TPS259474L（eFuse）、U4 = TPS22965。", 30, 184.5, 1.3, False),
    ("　U3 は過電流が約 8ms 続くと遮断して保持する（P5V_OFF で復帰）。U1 は同じ部品のチューブ品。", 30, 189, 1.3, False),
]

# ------------------------------------------------------------ output
def write_tables(out):
    """intended_nets.txt and bom.csv"""
    nets = d.netlist()
    with open(os.path.join(out, "intended_nets.txt"), "w", encoding="utf-8") as f:
        for n in sorted(nets):
            f.write(n + ": " + " ".join(f"{r}.{p}" for r, p in sorted(nets[n])) + "\n")
    groups = {}
    for p in d.refs.values():
        if p.ref.startswith("#"):
            continue
        key = (p.value, p.sym.lib_id.split(":")[1], p.fp, p.mpn, p.dnp)
        groups.setdefault(key, []).append(p)
    import re
    def refkey(r):
        m = re.match(r"([A-Z]+)(\d+)", r)
        return (m.group(1), int(m.group(2)))
    rows = []
    for key, ps in groups.items():
        refs = sorted((p.ref for p in ps), key=refkey)
        notes = sorted({p.note for p in ps if p.note})
        rows.append((refkey(refs[0]), [" ".join(refs), len(refs), key[0], key[1], key[2], key[3], "DNP" if key[4] else "", "; ".join(notes)]))
    with open(os.path.join(out, "bom.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Reference", "Qty", "Value", "Symbol", "Footprint", "Part number / candidate", "DNP", "Note"])
        for _, r in sorted(rows):
            w.writerow(r)
    single = sorted(n for n, p in nets.items() if len(p) < 2)
    print("parts", len([r for r in d.refs if not r.startswith("#")]), "nets", len(nets))
    print("single-pin nets:", single)

if __name__ == "__main__":
    out = sys.argv[1]
    write(d, out)
    write_tables(out)
