import sys
from PIL import Image, ImageDraw, ImageFont
font = ImageFont.truetype('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf', 40)
fs = ImageFont.truetype('/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf', 26)
for side, note in [('F', '表面（上から見た図）'), ('B', '裏面（裏から見た図・左右反転）')]:
    a = Image.open(f'chk_v2v/view_{side}.png').convert('RGB')
    b = Image.open(f'chk_v21v/view_{side}.png').convert('RGB')
    w, h = a.size
    pad, head = 30, 110
    out = Image.new('RGB', (w*2 + pad*3, h + head + pad), 'white')
    out.paste(a, (pad, head)); out.paste(b, (w + pad*2, head))
    d = ImageDraw.Draw(out)
    d.text((pad, 12), 'v2（修正前）', fill=(190, 30, 30), font=font)
    d.text((w + pad*2, 12), 'v2.1（修正後）', fill=(20, 120, 40), font=font)
    d.text((pad, 62), 'シルク印字 ' + note, fill=(60, 60, 60), font=fs)
    d.text((w + pad*2, 62), 'シルク印字 ' + note, fill=(60, 60, 60), font=fs)
    out.save(f'deliv/compare_{side}.png')
    print(side, out.size)
