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

# ---------- subtitles ----------
def build_chunks():
    ch=[];cur=[]
    for i,(w,s,e) in enumerate(WORDS):
        cur.append(i)
        txt=" ".join(WORDS[j][0].lstrip("*") for j in cur)
        nxt=WORDS[i+1] if i+1<len(WORDS) else None
        brk = w.endswith((",",".")) or len(cur)>=3 or len(txt)>=19 or (nxt and nxt[1]-e>0.25)
        if nxt and len(txt+" "+nxt[0])>24: brk=True
        if brk: ch.append(cur); cur=[]
    if cur: ch.append(cur)
    out=[]
    for k,c in enumerate(ch):
        s=T(WORDS[c[0]][1]); e=T(WORDS[c[-1]][2])+0.25
        if k+1<len(ch): e=min(e,T(WORDS[ch[k+1][0]][1]))
        out.append((c,s,e))
    return out
CHUNKS=build_chunks()
FSUB=F("xb",68)
def sub_sprite(c, active):
    spans=[]
    for n,j in enumerate(c):
        w=WORDS[j][0]; kw=w.startswith("*"); w=w.lstrip("*").rstrip(",.")
        col = GOLD if (j==active or kw and j<=active) else WHITE
        if j>active: col=(255,255,255)
        spans.append((w+(" " if n<len(c)-1 else ""),col))
    return text_sprite(spans,FSUB)

def draw_subs(cv, t, y):
    for c,s,e in CHUNKS:
        if s<=t<e:
            active=c[0]
            for j in c:
                if T(WORDS[j][1])<=t+0.02: active=j
            spr=sub_sprite(c,active)
            k=(t-s)/0.18; sc=0.92+0.08*eo(k); a=eo(k*1.3)
            if t>e-0.08: a*=clamp((e-t)/0.08)
            place(cv,spr,Wd/2,y+12*(1-eo(k)),sc,a)

# ---------- scene definitions (orig times -> output) ----------
HOOK=(T(0.743),T(2.70))
SEARCH=(T(4.50),T(8.33))
CHART=(T(9.94),T(13.08))
FORMULA=(T(15.711),T(21.62))
LEADS=(T(24.557),T(28.35))
CTA0=T(33.70)
def inr(t,r): return r[0]<=t<r[1]

# ---------- B-roll renderers ----------
def scene_search(cv, t):
    t0=SEARCH[0]; lt=t-t0
    place(cv,text_sprite([("ЖАҢА ЖЫЛ АЛДЫНДА",GOLD)],F("sb",34),track=6),Wd/2,330,1,eo(lt/0.4))
    place(cv,text_sprite([("Адамдар не іздейді?",WHITE)],F("xb",72)),Wd/2,420,0.95+0.05*eo(lt/0.4),eo(lt/0.4))
    # search bar
    bar=rrect(900,120,60,(255,255,255,245)); a=eo((lt-0.1)/0.35)
    place(cv,bar,Wd/2,600+20*(1-a),1,a)
    q="Жаңа жылға сыйлық..."; n=int(clamp((lt-0.3)/1.2)*len(q))
    if a>0.5:
        cv.alpha_composite(text_sprite([(q[:n]+("|" if int(t*3)%2==0 else " "),(30,30,36))],F("m",44),shadow=False),(130,600-int(F("m",44).getmetrics()[0]/2)-48))
        # magnifier
        d=ImageDraw.Draw(cv); d.ellipse((92-24+20,600-22,92+22+20,600+18),outline=(30,30,36),width=5); d.line((92+20+16,600+14,92+20+30,600+30),fill=(30,30,36),width=6)
    items=[("Сыйлықтар",4.60),("Киімдер",5.22),("Сертификаттар",5.88),("Қызметтер",6.94)]
    for i,(name,ot) in enumerate(items):
        tt=T(ot); y=800+i*150
        card=rrect(820,118,28,(255,255,255,24),outline=(255,255,255,40),width=2)
        if t>=tt:
            k=(t-tt)/0.4
            sx=Wd/2+60*(1-eo(k)); al=eo(k*1.3)
            place(cv,card,sx,y,1,al)
            place(cv,text_sprite([(f"0{i+1}",GOLD)],F("db",40),shadow=False),sx-330,y,1,al)
            place(cv,text_sprite([(name,WHITE)],F("b",54),shadow=False),sx-250+text_sprite([(name,WHITE)],F("b",54),shadow=False).width/2-40,y,1,al)
            place(cv,text_sprite([("→",GREY)],F("m",48),shadow=False),sx+340,y,1,al)

def scene_chart(cv, t, base):
    t0=CHART[0]; lt=t-t0
    place(cv,text_sprite([("СІЗ ОЙЛАНЫП ЖҮРГЕНДЕ",GREY)],F("sb",34),track=6),Wd/2,330,1,eo(lt/0.4))
    place(cv,text_sprite([("Конкуренттер ",WHITE),("өсіп жатыр",GOLD)],F("xb",70)),Wd/2,420,1,eo(lt/0.4))
    X0,X1,Y0,Y1=120,960,620,1260
    d=np.array(cv)  # RGBA
    for i in range(5):
        y=int(Y0+i*(Y1-Y0)/4); cv2.line(d,(X0,y),(X1,y),(255,255,255,26),2,cv2.LINE_AA)
    p=eio((lt-0.2)/2.3); N=80
    xs=np.linspace(0,1,N)
    comp=[(X0+(X1-X0)*x, Y1-(Y1-Y0)*(0.08+0.84*(x**2.2)+0.03*math.sin(x*9))) for x in xs]
    you=[(X0+(X1-X0)*x, Y1-(Y1-Y0)*(0.08+0.06*x+0.015*math.sin(x*7))) for x in xs]
    m=max(2,int(N*p))
    for pts,col,wid in [(you,(150,154,165,255),8),(comp,(87,200,255,255)[::-1][1:]+(255,),12)]:
        pass
    cv2.polylines(d,[np.int32(you[:m])],False,(150,154,165,255),8,cv2.LINE_AA)
    cv2.polylines(d,[np.int32(comp[:m])],False,(255,200,87,90),26,cv2.LINE_AA)
    cv2.polylines(d,[np.int32(comp[:m])],False,(255,200,87,255),11,cv2.LINE_AA)
    ex,ey=comp[m-1]; cv2.circle(d,(int(ex),int(ey)),18,(255,200,87,255),-1,cv2.LINE_AA)
    cv2.circle(d,(int(ex),int(ey)),30+int(6*math.sin(t*8)),(255,200,87,120),3,cv2.LINE_AA)
    yx,yy_=you[m-1]; cv2.circle(d,(int(yx),int(yy_)),14,(150,154,165,255),-1,cv2.LINE_AA)
    cv.paste(Image.fromarray(d))
    if p>0.25:
        a=eo((p-0.25)/0.3)
        lab=text_sprite([("Конкуренттер",GOLD)],F("b",40)); place(cv,lab,min(ex,X1-lab.width/2+30),ey-70,1,a)
        lab2=text_sprite([("Сіз",GREY)],F("b",40)); place(cv,lab2,yx,yy_-60,1,a)
    tt=T(11.76)
    if t>tt:
        pop(cv,rrect(330,86,43,(255,200,87,255)),Wd/2,1360-110,t,tt)
        pop(cv,text_sprite([("+ продажа ↑",INK)],F("xb",44),shadow=False),Wd/2,1360-110,t,tt)

def scene_formula(cv, t, frame):
    t0,t1=FORMULA; lt=t-t0
    # top: speaker panel (rounded) 1080x1040
    top=speaker(frame,1.0+0.04*eio(lt/(t1-t0)),540,620)
    k=eo(lt/0.45)
    ph=int(1920-(1920-1000)*k)  # panel shrinks from full to 1000
    sp=Image.fromarray(top[0:Ht]).convert("RGBA")
    yoff=int((ph-1920)*0.35)
    cv.paste(sp,(0,yoff))
    # bottom panel
    panel_y=ph-40
    if panel_y<Ht:
        bg=Image.fromarray(broll_bg(t)).convert("RGBA").crop((0,0,Wd,Ht-panel_y))
        mask=rrect(Wd,Ht-panel_y+60,48,(255,255,255,255)).split()[3].crop((0,0,Wd,Ht-panel_y))
        cv.paste(bg,(0,panel_y),mask)
    if k<0.6: return
    by=1000-40
    place(cv,text_sprite([("САПАЛЫ ЗАЯВКА ФОРМУЛАСЫ",GOLD)],F("sb",32),track=6),Wd/2,by+95,1,eo((lt-0.3)/0.4))
    items=[("Аудитория","дұрыс",17.78),("Оффер","дұрыс",18.72),("Креатив","сапалы",19.42),("Сату","сауатты",20.04)]
    for i,(name,adj,ot) in enumerate(items):
        tt=T(ot); col=i%2; row=i//2
        cx=290+col*500; cy=by+260+row*250
        if t<tt:
            place(cv,rrect(460,215,32,(255,255,255,10),outline=(255,255,255,30),width=2),cx,cy,1,eo((lt-0.4)/0.4)*0.8)
            continue
        kk=(t-tt)/0.4
        place(cv,rrect(460,215,32,(255,255,255,235)),cx,cy,0.9+0.1*eback(kk),eo(kk*1.4))
        al=eo((kk-0.15)*1.6)
        place(cv,text_sprite([(f"0{i+1}",GOLD[:3])],F("db",34),shadow=False),cx-170,cy-58,1,al)
        place(cv,text_sprite([(adj,(110,112,122))],F("m",32),shadow=False),cx+150-text_sprite([(adj,(110,112,122))],F("m",32),shadow=False).width/2+40,cy-58,1,al)
        nm=text_sprite([(name,INK)],F("xb",54),shadow=False)
        place(cv,nm,cx-190+nm.width/2-40,cy+30,1,al)
    tt=T(21.26)
    if t>tt:
        pop(cv,text_sprite([("= Сапалы заявкалар",WHITE)],F("xb",50)),Wd/2,by+770,t,tt,dur=0.3)

def scene_leads(cv, t):
    t0=LEADS[0]; lt=t-t0
    place(cv,text_sprite([("ТАРГЕТ ЖАРНАМА НӘТИЖЕСІ",GOLD)],F("sb",32),track=6),Wd/2,290,1,eo(lt/0.4))
    place(cv,text_sprite([("Сапалы ",WHITE),("лидтер",GOLD)],F("xb",76)),Wd/2,380,1,eo(lt/0.4))
    # phone
    a=eo((lt-0.05)/0.45); py=860+80*(1-a)
    place(cv,rrect(620,780,86,(28,29,35,255),outline=(70,72,82,255),width=6),Wd/2,py+60,1,a)
    place(cv,rrect(160,34,17,(10,10,12,255)),Wd/2,py-290,1,a)
    notes=[("Жаңа заявка","Instagram · Директ",25.0),("Жаңа заявка","TikTok · Форма",25.9),
           ("Жаңа клиент","Instagram · Директ",26.9),("Жаңа заявка","TikTok · Директ",27.5)]
    shown=[n for n in notes if t>=T(n[2])]
    for idx,(h,sub,ot) in enumerate(shown):
        tt=T(ot); order=len(shown)-1-idx  # newest on top
        k=(t-tt)/0.45
        y=py-185+order*165+(-60*(1-eo(k)) if order==0 else 0)
        # slide down for older ones
        if order>0:
            prevt=T(shown[idx+1][2]); y-=175*(1-eo((t-prevt)/0.4))
        al=eo(k*1.5) if order==0 else 1.0
        if order>3: continue
        card=rrect(540,150,30,(255,255,255,245)); place(cv,card,Wd/2,y,0.94+0.06*eo(k),al)
        dot=rrect(76,76,22,(255,200,87,255)); place(cv,dot,Wd/2-200,y,1,al)
        place(cv,text_sprite([("✓",INK)],F("xb",40),shadow=False),Wd/2-200,y,1,al)
        hs=text_sprite([(h,INK)],F("b",38),shadow=False); place(cv,hs,Wd/2-140+hs.width/2-40,y-24,1,al)
        ss=text_sprite([(sub,(110,112,122))],F("m",30),shadow=False); place(cv,ss,Wd/2-140+ss.width/2-40,y+24,1,al)
        place(cv,text_sprite([("қазір",(150,150,158))],F("m",26),shadow=False),Wd/2+210,y-26,1,al)

# ---------- overlays on speaker scenes ----------
def hook_overlay(cv, t):
    t0=T(0.84); t1=T(1.56)
    # top gradient for legibility
    if t>=HOOK[0]:
        if "hookgrad" not in _cache:
            g=np.zeros((900,Wd,4),np.uint8); g[...,3]=(np.linspace(200,0,900)[:,None]).astype(np.uint8); _cache["hookgrad"]=Image.fromarray(g)
        cv.alpha_composite(_cache["hookgrad"],(0,0))
    if t>=t0:
        k=(t-t0)/0.5
        s=text_sprite([("ЖЕЛТОҚСАН",WHITE)],F("dblk",124),track=3)
        # mask reveal from bottom
        h=int(s.height*eo(k)); cut=s.crop((0,s.height-h,s.width,s.height)) if h>0 else None
        if cut: place(cv,s,Wd/2,330,0.97+0.03*eo(k),eo(k*1.2))
        d=ImageDraw.Draw(cv); lw=int(420*eio((t-t0-0.15)/0.5))
        if lw>0: d.rounded_rectangle((Wd/2-lw,425,Wd/2+lw,433),4,fill=GOLD)
    if t>=t1:
        pop(cv,text_sprite([("продажаның айы",GOLD)],F("sb",76)),Wd/2,505,t,t1)

def keyword_overlays(cv, t):
    # "ЖЕТКІЛІКСІЗ"
    t0=T(14.72); e=T(15.37)
    if t0<=t<e+0.01:
        k=(t-t0)/0.3
        pop(cv,text_sprite([("Жай ғана қосу —",WHITE)],F("sb",52)),Wd/2,260,t,t0-0.05)
        w=int(720*eo(k))
        if w>0:
            box=rrect(720,140,22,(255,77,77,255)).crop((0,0,w,140)); cv.alpha_composite(box,(int(Wd/2-360),330))
        if k>0.35: place(cv,text_sprite([("ЖЕТКІЛІКСІЗ",WHITE)],F("dblk",96),shadow=False),Wd/2,400,1,eo((k-0.35)*2))
    # platforms
    for name,dotc,ot,cx in [("Instagram",(225,48,108,255),22.16,330),("TikTok",(37,244,238,255),22.96,750)]:
        tt=T(ot); e=T(24.40)
        if tt<=t<e:
            place_pill(cv,name,dotc,cx,300,t,tt)
    # clients flow
    tt=T(31.46); e=T(33.50)
    if tt<=t<e:
        cs=text_sprite([("КЛИЕНТТЕР АҒЫНЫ",WHITE)],F("dblk",76)); pop(cv,cs,Wd/2-45,300,t,tt)
        if t>tt+0.1:
            k=(t-tt-0.1)/0.5; d=ImageDraw.Draw(cv); x=Wd/2-45+cs.width/2+20; y=300+40-int(30*eo(k))
            al=int(255*eo(k*1.5)); d.polygon([(x,y-60),(x-36,y-10),(x+36,y-10)],fill=GOLD+(al,)); d.rectangle((x-12,y-12,x+12,y+40),fill=GOLD+(al,))

def place_pill(cv,name,dotc,cx,cy,t,tt):
    key=("pill",name)
    if key not in _cache:
        ts=text_sprite([(name,WHITE)],F("b",48),shadow=False); w=ts.width-80+120
        p=rrect(w,100,50,(20,20,26,215),outline=(255,255,255,60),width=2).copy()
        d=ImageDraw.Draw(p); d.ellipse((30,36,58,64),fill=dotc)
        p.alpha_composite(ts,(70-40,50-ts.height//2)); _cache[key]=p
    pop(cv,_cache[key],cx,cy,t,tt)

def cta_overlay(cv,t):
    if t<CTA0: return
    lt=t-CTA0; k=eo(lt/0.5)
    y=1390+120*(1-k)
    card=rrect(900,330,44,(14,15,19,225),outline=(255,255,255,40),width=2)
    place(cv,card,Wd/2,y,1,k)
    place(cv,text_sprite([("ТАРГЕТ ЖАРНАМА · INSTAGRAM · TIKTOK",GOLD)],F("sb",28),shadow=False,track=4),Wd/2,y-110,1,k)
    pulse=1+0.035*math.sin(max(0,lt-0.5)*6.5) if lt>0.5 else 1
    glow=rrect(700,120,60,(255,200,87,int(70+50*math.sin(lt*6.5)) if lt>0.5 else 0))
    place(cv,glow,Wd/2,y+10,pulse*1.06,k)
    place(cv,rrect(660,112,56,(255,255,255,255)),Wd/2,y+10,pulse,k)
    bt=text_sprite([("WhatsApp-қа жазыңыз  →",INK)],F("xb",44),shadow=False); place(cv,bt,Wd/2+22,y+10,pulse,k)
    place(cv,rrect(30,30,15,(37,211,102,255)),Wd/2+22-bt.width/2+40-26,y+10,pulse,k)
    place(cv,text_sprite([("↑ Сілтемеге өтіңіз",(200,202,210))],F("m",32),shadow=False),Wd/2,y+115,1,eo((lt-0.3)/0.5))

# ---------- speaker framing ----------
PUNCH=[(T(9.06),0.06),(T(10.20),0.05),(T(14.72),0.13),(T(25.16),0.06),(T(29.36),0.07),(T(31.46),0.06),(T(35.02),0.06)]
def seg_index(t):
    acc=0
    for i,(a,b) in enumerate(KEEPS):
        acc+=b-a
        if t<acc: return i,acc-(b-a)
    return len(KEEPS)-1,acc
def framing(t):
    i,start=seg_index(t)
    base=[1.16,1.0,1.08,1.0,1.04,1.0,1.06,1.0,1.10,1.0,1.06,1.06,1.0,1.04][i]
    s=base+0.035*eio((t-start)/3.0)
    if i==0:
        s=1.24-0.10*eo((t-start)/1.2)
        if t>=T(2.73): s=1.0+0.035*eio((t-T(2.73))/3.0)
    for pt,amt in PUNCH:
        if start<=pt<=t: s+=amt*eo((t-pt)/0.22)
    return s

# ---------- SFX map ----------
for tt,kind in [(0.0,"whoosh"),(T(0.84),"hit"),(T(1.56),"pop"),(SEARCH[0]-0.12,"whoosh")]+\
    [(T(x),"pop") for x in (4.60,5.22,5.88,6.94)]+[(SEARCH[1]-0.1,"whoosh_s"),(CHART[0]-0.12,"whoosh"),(T(11.76),"pop"),
    (CHART[1]-0.1,"whoosh_s"),(T(14.72),"hit"),(FORMULA[0]-0.05,"whoosh")]+[(T(x),"pop") for x in (17.78,18.72,19.42,20.04,21.26)]+\
    [(T(22.16),"pop"),(T(22.96),"pop"),(LEADS[0]-0.12,"whoosh")]+[(T(x),"ding") for x in (25.0,25.9,26.9,27.5)]+\
    [(LEADS[1]-0.1,"whoosh_s"),(T(31.46),"pop"),(CTA0-0.05,"whoosh"),(T(35.44),"pop")]:
    SFX.append((round(tt,3),kind))
json.dump(SFX,open("sfx.json","w"))

# ---------- main loop ----------
def main(only=None):
    nfr=int(DUR*FPS)
    dec=subprocess.Popen(["ffmpeg","-v","error","-i","graded.mp4","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    if only is None:
        enc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{Wd}x{Ht}","-r","30","-i","-",
            "-c:v","libx264","-crf","16","-preset","slow","-pix_fmt","yuv420p","video_only.mp4"],stdin=subprocess.PIPE)
    cur=-1; frame=None
    for n in range(nfr):
        t=n/FPS
        oi=int(round(n2o(t+0.5/FPS)*FPS-0.5))
        while cur<oi:
            buf=dec.stdout.read(Wd*Ht*3)
            if len(buf)<Wd*Ht*3: break
            frame=np.frombuffer(buf,np.uint8).reshape(Ht,Wd,3); cur+=1
        if only is not None and n not in only: continue
        if inr(t,SEARCH) or inr(t,CHART) or inr(t,LEADS):
            r=SEARCH if inr(t,SEARCH) else CHART if inr(t,CHART) else LEADS
            cv=Image.fromarray(broll_bg(t)).convert("RGBA")
            {id(SEARCH):scene_search,id(LEADS):scene_leads}.get(id(r),lambda c,tt:scene_chart(c,tt,None))(cv,t)
            # smooth in: blend from speaker
            k=(t-r[0])/0.28
            if k<1:
                sp=Image.fromarray(speaker(frame,framing(t))).convert("RGBA")
                bl=Image.blend(sp,cv,eio(k)); cv=bl
            draw_subs(cv,t,1500)
        elif inr(t,FORMULA):
            cv=Image.new("RGBA",(Wd,Ht),(0,0,0,255)); scene_formula(cv,t,frame); draw_subs(cv,t,890)
        else:
            cv=Image.fromarray(speaker(frame,framing(t))).convert("RGBA")
            if inr(t,HOOK): hook_overlay(cv,t)
            else:
                keyword_overlays(cv,t); cta_overlay(cv,t)
                draw_subs(cv,t,1110 if t>=CTA0 else 1330)
        out=np.array(cv.convert("RGB"))
        if only is not None: Image.fromarray(out).resize((540,960)).save(f"frames/t_{n:04d}.jpg",quality=88)
        else: enc.stdin.write(out.tobytes())
        if n%60==0: print(n,"/",nfr,flush=True)
    if only is None: enc.stdin.close(); enc.wait()
    dec.kill()

if __name__=="__main__":
    if len(sys.argv)>1: main(set(int(float(x)*FPS) for x in sys.argv[1:]))
    else: main()
