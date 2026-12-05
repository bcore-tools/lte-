#!/bin/sh
# usage: final.sh <route json> <unrouted project dir> <tag>
# fixup -> apply -> DRC -> stitching vias -> DRC -> export -> Gerber continuity -> IR drop -> plane necks -> noise / USB checks
R=$1; P=$2; T=$3
export V3PLANE=${V3PLANE:-0}     # board v2: +3V3 has no In2 area (cells.py and apply.py read this)
H=$(cd $(dirname $0) && pwd); C=$H/../chk; SIM=$H/../sim
export LTE_PROJ=${LTE_PROJ:-/home/user/lte-/docs/kicad/20261205_1823_lte-module_schematic_v4}
export KICAD9_3DMODEL_DIR=/tmp/claude-0/-home-user-lte-/32e327ce-b3d5-5cb6-ad94-f191a88b44b4/scratchpad/dl3d/x/usr/share/kicad/3dmodels
NETS=${NETS:-/home/user/lte-/docs/src/20261205_1823_schematic_v4/intended_nets.txt}
O=$H/res_$T; mkdir -p $O
cd $H
python3 fixup.py $R ${T}_fix.json > $O/01_fixup.txt 2>&1
python3 apply.py $P ${T}_fix.json $H/$T > $O/02_apply.txt 2>&1
sh drc.sh $T > $O/03_drc_before_stitch.txt 2>&1
python3 $C/stitch.py $T/lte-module.kicad_pcb 0.45 0.25 2.0 2.5 $O/stitch.json > $O/04_stitch.txt 2>&1
python3 $C/addvias.py $T/lte-module.kicad_pcb $O/stitch.json >> $O/04_stitch.txt 2>&1
sh drc.sh $T > $O/05_drc.txt 2>&1
cp $T/drc.json $O/drc.json
rm -rf $O/out; sh export.sh $T $O/out $T > $O/06_export.txt 2>&1
rm -rf $O/g; mkdir -p $O/g; (cd $O/g && unzip -qo ../out/${T}_gerber.zip)
python3 gcheck.py $O/g/gerber $T/lte-module.kicad_pcb $NETS 1270 "VBUS_PC=VBUS_PCJ" > $O/07_gcheck.txt 2>&1
G=$O/g/gerber; B=$T/lte-module.kicad_pcb
{
python3 irdrop.py $G $B vin_p "Q1.1,Q1.2,Q1.3:3.4" "L3.1:-3.4"
MAP=$O/jmap_vin_l python3 irdrop.py $G $B vin_l "L3.2:3.4" "U2.10,U2.11,U2.12:-2.7" "D3.2:-0.7"
python3 irdrop.py $G $B p5v2 "L1.2:4.0" "U3.5:-4.0"
MAP=$O/jmap_p5v python3 irdrop.py $G $B p5v "U3.6:4.0" "J11.2,J11.4:-4.0"
python3 irdrop.py $G $B p3v3 "L2.2:2.0" "U4.1,U4.2:-2.0"
python3 irdrop.py $G $B u4out "U4.7,U4.8:2.0" "R93.1,R94.1:-2.0"
MAP=$O/jmap_mdm python3 irdrop.py $G $B mdm "R93.2,R94.2:2.0" "J1.2,J1.39,J1.41,J1.52:-2.0"
python3 irdrop.py $G $B mdm_j12 "J12.1:2.0" "J1.2,J1.39,J1.41,J1.52:-2.0"
} > $O/08_irdrop.txt 2>&1
python3 $C/jmapfig.py $O $O/In2_current.png > /dev/null 2>&1
{
CU_INNER_UM=17.5 python3 irdrop.py $G $B vin_p "Q1.1,Q1.2,Q1.3:3.4" "L3.1:-3.4"
CU_INNER_UM=17.5 python3 irdrop.py $G $B vin_l "L3.2:3.4" "U2.10,U2.11,U2.12:-2.7" "D3.2:-0.7"
CU_INNER_UM=17.5 python3 irdrop.py $G $B p5v2 "L1.2:4.0" "U3.5:-4.0"
CU_INNER_UM=17.5 python3 irdrop.py $G $B p5v "U3.6:4.0" "J11.2,J11.4:-4.0"
CU_INNER_UM=17.5 python3 irdrop.py $G $B p3v3 "L2.2:2.0" "U4.1,U4.2:-2.0"
CU_INNER_UM=17.5 python3 irdrop.py $G $B u4out "U4.7,U4.8:2.0" "R93.1,R94.1:-2.0"
CU_INNER_UM=17.5 python3 irdrop.py $G $B mdm "R93.2,R94.2:2.0" "J1.2,J1.39,J1.41,J1.52:-2.0"
CU_INNER_UM=17.5 python3 irdrop.py $G $B mdm_j12 "J12.1:2.0" "J1.2,J1.39,J1.41,J1.52:-2.0"
} > $O/08_irdrop_inner17.txt 2>&1
{
[ "${V3PLANE:-0}" = 1 ] && python3 neck.py $B +3V3 In2.Cu 44.5,73.0 38.0,62.3
python3 neck.py $B +3V3_MDM In2.Cu 46.8,60.6 53.2,7.2
python3 neck.py $B +3V3_MDM In2.Cu 46.8,60.6 63.0,22.5
python3 neck.py $B +3V3_MDM In2.Cu 46.8,60.6 56.0,40.0
python3 neck.py $B +3V3_MDM In2.Cu 63.6,72.6 56.0,40.0
python3 neck.py $B VIN_L In2.Cu 29.4,64.4 48.0,51.5
python3 neck.py $B +5V In2.Cu 7.0,48.0 9.0,7.0     # end in the plane just before the header (9.0,3.0 lay between the two 5V pins)
} > $O/09_neck.txt 2>&1
python3 $C/checks.py $B > $O/10_checks.txt 2>&1
python3 $C/gndcheck.py $B > $O/11_gndcheck.txt 2>&1
python3 $C/usbpaths.py $B $O/usb > $O/12_usb.txt 2>&1
for k in pi_usba pc pc_pic; do for d in fwd rev; do python3 $SIM/usb/usbsi.py $O/usb/path_${k}_${d}.json $O/usb/${k}_${d} > /dev/null 2>&1; done; done
for k in pi_usba pc pc_pic; do python3 $SIM/usb/usbsi.py $O/usb/path_${k}_fwd_p.json $O/usb/${k}_skew $O/usb/path_${k}_fwd_m.json > /dev/null 2>&1; done
grep -h -E "^(reference|board )" $O/usb/*.txt > $O/13_usbsi.txt 2>&1
python3 $C/heights.py $B $KICAD9_3DMODEL_DIR $O/heights.json > $O/14_heights.txt 2>&1
for L in F.Cu In2.Cu B.Cu; do python3 $C/zoneview.py $B $L $O/zones_$L.png 10 > /dev/null 2>&1; done
echo "done $T"; tail -3 $O/05_drc.txt; head -3 $O/07_gcheck.txt
