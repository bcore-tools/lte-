"""copy a placement json with some parts moved: python3 moveparts.py in.json out.json moves.json
moves.json: {"REF": [x, y, rot, side], ...}; the courtyard box (for the pictures) follows the part, w/h swap on a quarter turn"""
import sys, json
f = json.load(open(sys.argv[1])); mv = json.load(open(sys.argv[3]))
for r, (x, y, rot, side) in mv.items():
    ox, oy, orot, oside = f["place"][r]
    b = f["box"][r]
    w, h = b[2] - b[0], b[3] - b[1]
    if (rot - orot) % 180:
        w, h = h, w
    # keep the offset of the box centre from the part origin (turned with the part)
    cx, cy = (b[0] + b[2]) / 2 - ox, (b[1] + b[3]) / 2 - oy
    import math
    a = math.radians(-(rot - orot)) if side == oside else math.radians(-(rot - orot))
    if side != oside:
        cx = -cx
    dx, dy = cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a)
    f["place"][r] = [x, y, rot, side]
    f["box"][r] = [x + dx - w / 2, y + dy - h / 2, x + dx + w / 2, y + dy + h / 2, side]
json.dump(f, open(sys.argv[2], "w"))
print("moved", len(mv))
