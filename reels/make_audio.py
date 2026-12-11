# Synthesizes royalty-free soft cinematic pad music + whoosh / impact SFX.
import numpy as np, wave
SR=48000
def save(name,x):
    x=np.clip(x,-1,1); st=np.stack([x[0],x[1]],1) if x.ndim==2 else np.stack([x,x],1)
    w=wave.open(name,'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st*32767).astype(np.int16).tobytes()); w.close()
def lp(x,fc):
    a=np.exp(-2*np.pi*fc/SR); y=np.zeros_like(x); s=0.0
    for i in range(len(x)): s=(1-a)*x[i]+a*s; y[i]=s
    return y
def lpv(x,fcs):
    y=np.zeros_like(x); s=0.0
    for i in range(len(x)):
        a=np.exp(-2*np.pi*fcs[i]/SR); s=(1-a)*x[i]+a*s; y[i]=s
    return y
n2f=lambda m:440*2**((m-69)/12)
rng=np.random.default_rng(7)

# ---- music: 72 bpm, 4 beats per chord, warm major-7/9 voicings
DUR=64; N=DUR*SR; t=np.arange(N)/SR
beat=60/72; bar=4*beat
chords=[[50,57,61,64,69],[47,54,57,62,66],[43,50,54,59,62],[45,52,57,59,64]]  # Dmaj9, Bm9, Gmaj7, Asus
L=np.zeros(N); R=np.zeros(N)
nb=int(DUR/bar)+1
for b in range(nb):
    ch=chords[b%4]; st=int(b*bar*SR); ln=int(bar*1.6*SR); en=min(N,st+ln)
    if st>=N: break
    tt=np.arange(en-st)/SR
    env=np.minimum(1,tt/1.2)*np.exp(-np.maximum(0,tt-bar)/0.6)
    for k,m in enumerate(ch):
        f=n2f(m)
        for d,pan in ((-0.12,0.3),(0.12,0.7)):
            ff=f*2**(d/12/10)
            v=(np.sin(2*np.pi*ff*tt+rng.uniform(0,6))+0.25*np.sin(4*np.pi*ff*tt))*env*0.045
            L[st:en]+=v*(1-pan); R[st:en]+=v*pan
    # sub
    f=n2f(ch[0]-12); v=np.sin(2*np.pi*f*tt)*env*0.07; L[st:en]+=v; R[st:en]+=v
    # soft felt-piano arpeggio
    for i in range(8):
        ps=st+int(i*beat/2*SR)
        if ps>=N: break
        m=ch[[0,2,3,4,3,2,1,3][i]]+12; f=n2f(m)
        pl=int(1.8*SR); pe=min(N,ps+pl); tp=np.arange(pe-ps)/SR
        v=(np.sin(2*np.pi*f*tp)+0.3*np.sin(4*np.pi*f*tp)+0.1*np.sin(6*np.pi*f*tp))*np.exp(-tp*2.6)*(1-np.exp(-tp*300))*0.05
        pan=0.35+0.3*((i%3)/2)
        L[ps:pe]+=v*(1-pan); R[ps:pe]+=v*pan
L=lp(L,3500); R=lp(R,3500)
# simple stereo "room": a few diffuse delays
for d,g in ((0.031,0.35),(0.047,0.3),(0.083,0.25),(0.121,0.2),(0.173,0.15)):
    k=int(d*SR); L[k:]+=g*R[:-k]*0.6; R[k:]+=g*L[:-k]*0.6
fade=np.ones(N); fi=int(2*SR); fo=int(4*SR); fade[:fi]=np.linspace(0,1,fi); fade[-fo:]=np.linspace(1,0,fo)
mus=np.stack([L*fade,R*fade]); mus/=np.abs(mus).max()/0.8
save('audio/music.wav',mus)

# ---- whoosh: noise through a sweeping low-pass, rise & fall
D=0.7; n=int(D*SR); tt=np.arange(n)/SR
noise=rng.standard_normal(n)
fc=300+3800*np.sin(np.pi*tt/D)**2
x=lpv(noise,fc)-lpv(noise,fc*0.25)
env=np.sin(np.pi*np.minimum(1,tt/D))**2
x=x*env; x/=np.abs(x).max()/0.7
pan=np.linspace(0.2,0.8,n)
save('audio/whoosh.wav',np.stack([x*(1-pan)*1.4,x*pan*1.4]))

# ---- soft impact: low thump with pitch drop + airy tail
D=1.4; n=int(D*SR); tt=np.arange(n)/SR
f=55+60*np.exp(-tt*18); ph=2*np.pi*np.cumsum(f)/SR
x=np.sin(ph)*np.exp(-tt*4.5)*(1-np.exp(-tt*600))
air=lp(rng.standard_normal(n),2500)*np.exp(-tt*6)*0.25
x=x+air; x/=np.abs(x).max()/0.75
save('audio/impact.wav',x)
print('ok')
