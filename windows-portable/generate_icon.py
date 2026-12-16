"""Recreate the original film bookend icon; requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw
assets=Path(__file__).resolve().parent/"assets"
s=4
im=Image.new('RGBA',(256*s,256*s))
d=ImageDraw.Draw(im)
def rr(box,r,fill): d.rounded_rectangle(tuple(int(v*s) for v in box),int(r*s),fill=fill)
def poly(points,fill): d.polygon([(int(x*s),int(y*s)) for x,y in points],fill=fill)
rr((8,8,248,248),52,'#142539')
rr((25,43,231,213),22,'#314B65')
for x in range(39,220,30):
    rr((x,51,x+16,63),3,'#99B1C6'); rr((x,193,x+16,205),3,'#99B1C6')
rr((36,75,120,183),12,'#37CBBF')
rr((136,75,220,183),12,'#FFB653')
rr((51,99,58,159),3,'#102E40')
poly([(68,129),(103,107),(103,151)],'#102E40')
poly([(153,107),(188,129),(153,151)],'#44331F')
rr((199,99,206,159),3,'#44331F')
im.save(str(assets/"app.png"))
im.save(str(assets/"app.ico"),sizes=[(16,16),(20,20),(24,24),(32,32),(40,40),(48,48),(64,64),(128,128),(256,256)])
