# Builds assets/nq-avatar-harbor-backdrop.webp from the approved Melody Harbor overlook layers.
# Usage: python3 tools/avatar-art/compose_builder_backdrop.py 1218 2172 3.2 2.0 out.png
# (crop x0 x1 of the 2172 px panorama, city blur, foreground blur). Then save as WebP q84.
from PIL import Image, ImageFilter, ImageEnhance
import sys
import os
A=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','assets')+'/'
L={n:Image.open(A+f'nq-overlook-{n}-v2.webp').convert('RGBA') for n in ['sky','mountains','city','foreground']}
x0,x1=int(sys.argv[1]),int(sys.argv[2]); blur_city=float(sys.argv[3]); blur_fg=float(sys.argv[4]); out=sys.argv[5]
box=(x0,0,x1,724)
c=L['sky'].crop(box)
m=L['mountains'].crop(box); c.alpha_composite(m)
city=L['city'].crop(box).filter(ImageFilter.GaussianBlur(blur_city))
c.alpha_composite(city)
haze=Image.new('RGBA',c.size,(235,244,255,38)); c.alpha_composite(haze)   # light atmospheric haze over the town
fg=L['foreground'].crop(box)
if blur_fg: fg=fg.filter(ImageFilter.GaussianBlur(blur_fg))
c.alpha_composite(fg)
c=ImageEnhance.Color(c.convert('RGB')).enhance(1.04)
c.save(out); print(out,c.size)
