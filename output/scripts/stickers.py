import cairosvg, io, re
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import numpy as np
IC='assets/simple-icons-16.40.0/package/icons/'
S=300
def glyph(name,size,color='#FFFFFF'):
    svg=open(IC+name+'.svg').read().replace('<svg ','<svg fill="%s" '%color,1)
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(),output_width=size,output_height=size))).convert('RGBA')
def rounded(size,r,fill):
    m=Image.new('L',(size,size),0); ImageDraw.Draw(m).rounded_rectangle([0,0,size-1,size-1],r,fill=255)
    im=Image.new('RGBA',(size,size)); 
    if isinstance(fill,Image.Image): im=fill.copy()
    else: im.paste(fill,(0,0,size,size))
    im.putalpha(m); return im
def finish(badge,name):
    # white sticker border + soft shadow
    pad=40; W=S+2*pad
    a=badge.split()[3]
    big=Image.new('L',(W,W)); big.paste(a,(pad,pad)); border=big.filter(ImageFilter.MaxFilter(17))
    out=Image.new('RGBA',(W,W),(0,0,0,0))
    sh=border.filter(ImageFilter.GaussianBlur(14)).point(lambda v:v*0.45)
    shadow=Image.new('RGBA',(W,W),(5,15,40,0)); shadow.putalpha(sh); out.alpha_composite(shadow,(0,10))
    wb=Image.new('RGBA',(W,W),(255,255,255,0)); wb.putalpha(border); out.alpha_composite(wb)
    out.alpha_composite(badge,(pad,pad)); out.save(f'st_{name}.png')
# Instagram gradient
y,x=np.mgrid[0:S,0:S]/S
d=np.clip((x*0.35+(1-y)*0.65),0,1)[...,None]
stops=[(0,(254,218,117)),(0.3,(250,126,30)),(0.55,(214,41,118)),(0.8,(150,47,191)),(1,(79,91,213))]
c=np.zeros((S,S,3))
for (p0,c0),(p1,c1) in zip(stops,stops[1:]):
    m=((d>=p0)&(d<=p1)); f=(d-p0)/(p1-p0)
    c=np.where(m,np.array(c0)*(1-f)+np.array(c1)*f,c)
g=Image.fromarray(c.astype('uint8')).convert('RGBA')
b=rounded(S,78,g); gl=glyph('instagram',190); b.alpha_composite(gl,((S-190)//2,(S-190)//2)); finish(b,'instagram')
# TikTok
b=rounded(S,78,(12,12,14,255)); sz=180; o=(S-sz)//2
b.alpha_composite(glyph('tiktok',sz,'#25F4EE'),(o-7,o-5)); b.alpha_composite(glyph('tiktok',sz,'#FE2C55'),(o+7,o+5)); b.alpha_composite(glyph('tiktok',sz,'#FFFFFF'),(o,o)); finish(b,'tiktok')
# WhatsApp
b=rounded(S,78,(37,211,102,255)); gl=glyph('whatsapp',196); b.alpha_composite(gl,((S-196)//2,(S-196)//2)); finish(b,'whatsapp')
