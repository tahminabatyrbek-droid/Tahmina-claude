import subprocess, json, math, sys, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from edl import o2n, n2o, DUR, KEEPS, CUT_POINTS, W as WORDS

FPS = 30; Wd, Ht = 1080, 1920
FD = "/usr/share/fonts/opentype/inter/"
def F(w, s): return ImageFont.truetype(FD + {"black":"Inter-Black.otf","xb":"Inter-ExtraBold.otf","b":"Inter-Bold.otf",
    "sb":"Inter-SemiBold.otf","m":"Inter-Medium.otf","r":"Inter-Regular.otf","db":"InterDisplay-Bold.otf","dblk":"InterDisplay-Black.otf"}[w], s)
WHITE=(255,255,255); GOLD=(255,200,87); RED=(255,77,77); INK=(14,15,19); GREY=(150,154,165)
SFX = []  # (time, kind)

# ---------- easing ----------
def clamp(x,a=0,b=1): return max(a,min(b,x))
def eo(x): x=clamp(x); return 1-(1-x)**3
def eio(x): x=clamp(x); return 4*x*x*x if x<.5 else 1-(-2*x+2)**3/2
def eback(x): x=clamp(x); c=1.70158; return 1+(c+1)*(x-1)**3+c*(x-1)**2
def T(o): return o2n(o)  # orig -> output time

# ---------- sprites ----------
_cache={}
def text_sprite(spans, font, shadow=True, track=0):
    key=(tuple(spans), font.path, font.size, shadow, track)
    if key in _cache: return _cache[key]
    # measure
    d=ImageDraw.Draw(Image.new("L",(1,1)))
    widths=[]
    for t,_ in spans:
        if track: widths.append(sum(d.textlength(ch,font=font)+track for ch in t)-track)
        else: widths.append(d.textlength(t,font=font))
    asc,desc=font.getmetrics(); pad=40
    w=int(sum(widths))+pad*2; h=asc+desc+pad*2
    img=Image.new("RGBA",(w,h),(0,0,0,0)); dr=ImageDraw.Draw(img); x=pad
    for (t,c),tw in zip(spans,widths):
        if track:
            for ch in t: dr.text((x,pad),ch,font=font,fill=c); x+=dr.textlength(ch,font=font)+track
            x-=track
        else: dr.text((x,pad),t,font=font,fill=c); x+=tw
    if shadow:
        a=img.split()[3].filter(ImageFilter.GaussianBlur(10)).point(lambda v:int(v*0.55))
        sh=Image.new("RGBA",(w,h),(0,0,0,0)); sh.putalpha(a)
        sh2=Image.new("RGBA",(w,h),(0,0,0,0)); sh2.paste(sh,(0,4)); img=Image.alpha_composite(sh2,img)
    _cache[key]=img; return img

def rrect(w,h,r,fill,outline=None,width=0,ss=2):
    key=("rr",w,h,r,fill,outline,width)
    if key in _cache: return _cache[key]
    im=Image.new("RGBA",(w*ss,h*ss),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.rounded_rectangle((0,0,w*ss-1,h*ss-1),r*ss,fill=fill,outline=outline,width=width*ss)
    im=im.resize((w,h),Image.LANCZOS); _cache[key]=im; return im

def place(canvas, spr, cx, cy, scale=1.0, alpha=1.0, anchor="c"):
    if alpha<=0.003 or scale<=0.01: return
    s=spr
    if abs(scale-1)>0.002: s=spr.resize((max(1,int(spr.width*scale)),max(1,int(spr.height*scale))),Image.BICUBIC)
    if alpha<0.999:
        a=s.split()[3].point(lambda v:int(v*alpha)); s=s.copy(); s.putalpha(a)
    x=int(cx-s.width/2) if anchor=="c" else int(cx); y=int(cy-s.height/2)
    canvas.alpha_composite(s,(x,y)) if x>=0 and y>=0 and x+s.width<=Wd and y+s.height<=Ht else canvas.paste(s,(x,y),s)

def pop(canvas, spr, cx, cy, t, t0, dur=0.35, rise=26, out=None, outdur=0.2):
    if t<t0: return
    k=(t-t0)/dur; a=eo(k*1.4); sc=0.86+0.14*eback(k); y=cy+rise*(1-eo(k))
    if out is not None and t>out: a*=1-eo((t-out)/outdur)
    place(canvas,spr,cx,y,sc,a)

# ---------- backgrounds ----------
rng=np.random.default_rng(3)
GRAIN=(rng.normal(0,1,(Ht//2,Wd//2))*5).astype(np.float32)
def broll_bg(t):
    yy,xx=np.mgrid[0:Ht:4,0:Wd:4]
    g=np.zeros((Ht//4,Wd//4,3),np.float32)+np.array([16,17,22],np.float32)
    # soft drifting glow
    cx=Wd*0.75+80*math.sin(t*0.6); cy=Ht*0.28+60*math.cos(t*0.5)
    d=np.exp(-(((xx-cx)**2+(yy-cy)**2)/(2*420**2)))[...,None]
    g+=d*np.array([70,52,14],np.float32)
    d2=np.exp(-(((xx-Wd*0.2)**2+(yy-Ht*0.8)**2)/(2*500**2)))[...,None]
    g+=d2*np.array([18,22,40],np.float32)
    g=cv2.resize(g,(Wd,Ht),interpolation=cv2.INTER_CUBIC)
    sh=int(t*30)%7
    gr=cv2.resize(np.roll(GRAIN,sh*13,axis=1),(Wd,Ht),interpolation=cv2.INTER_NEAREST)
    return np.clip(g+gr[...,None],0,255).astype(np.uint8)

yy,xx=np.mgrid[0:Ht,0:Wd]
VIG=(1-0.28*np.clip(((xx-Wd/2)/(Wd*0.75))**2+((yy-Ht*0.45)/(Ht*0.7))**2,0,1)).astype(np.float32)[...,None]
del yy,xx

def speaker(frame, s, ax=540, ay=640, ox=0, oy=0):
    M=np.float32([[s,0,ax*(1-s)+ox],[0,s,ay*(1-s)+oy]])
    out=cv2.warpAffine(frame,M,(Wd,Ht),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    return (out.astype(np.float32)*VIG).astype(np.uint8)

