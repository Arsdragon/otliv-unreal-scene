# A sheet of frames of a bot run:  python -I s2_sheet.py <dir with s_NNNN.png> <out.jpg> 20,80,114,...
import os, sys
from PIL import Image, ImageDraw, ImageFont

d, out, times = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(',')]
W, H, COLS = 480, 270, 4
rows = (len(times) + COLS - 1) // COLS
sheet = Image.new('RGB', (W * COLS, H * rows), (0, 0, 0))
try: font = ImageFont.truetype('arial.ttf', 18)
except OSError: font = ImageFont.load_default()
dr = ImageDraw.Draw(sheet)
for i, t in enumerate(times):
    im = Image.open(os.path.join(d, 's_%04d.png' % t)).convert('RGB').resize((W, H), Image.LANCZOS)
    x, y = (i % COLS) * W, (i // COLS) * H
    sheet.paste(im, (x, y))
    lab = '%d:%02d' % (t // 60, t % 60)
    dr.rectangle((x + 6, y + 6, x + 62, y + 30), fill=(0, 0, 0))
    dr.text((x + 12, y + 8), lab, fill=(230, 230, 230), font=font)
sheet.save(out, quality=88)
print(out, sheet.size)
