import numpy as np, wave, json
from scipy.signal import butter, sosfilt
from edl import KEEPS, DUR
SR=48000
def rd(p):
    w=wave.open(p); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
    return a.reshape(-1,w.getnchannels())
def wr(p,a):
    a=np.clip(a,-1,1); w=wave.open(p,"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((a*32767).astype(np.int16).tobytes()); w.close()
lp=lambda x,f,o=2: sosfilt(butter(o,f,'low',fs=SR,output='sos'),x,axis=0)
hp=lambda x,f,o=2: sosfilt(butter(o,f,'high',fs=SR,output='sos'),x,axis=0)
bp=lambda x,lo,hi: sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),x,axis=0)
# ---- voice cut ----
v=rd("voice48.wav"); parts=[]; F=int(0.012*SR)
for a,b in KEEPS:
    seg=v[int(a*SR):int(b*SR)].copy(); r=np.linspace(0,1,F)[:,None]
    seg[:F]*=r; seg[-F:]*=r[::-1]; parts.append(seg)
voice=np.concatenate(parts); N=len(voice)
wr("voice_cut.wav",voice)
# ---- music ----
t=np.arange(N)/SR; bpm=96; beat=60/bpm; bar=4*beat
mtof=lambda m:440*2**((m-69)/12)
chords=[[57,60,64,67,71],[53,57,60,64,69],[48,55,60,64,67],[55,59,62,66,69]]  # Am9 Fmaj7 Cadd9 G
roots=[45,41,48,43]
pad=np.zeros(N); bass=np.zeros(N); arp=np.zeros(N)
for i in range(int(DUR/bar)+2):
    s0=int(i*bar*SR); s1=min(N,int((i+1)*bar*SR))
    if s0>=N: break
    tt=np.arange(s1-s0)/SR; ch=chords[i%4]
    env=np.minimum(1,tt/0.4)*np.minimum(1,(bar-tt)/0.3)
    for m in ch:
        for d in (-0.08,0.08):
            f=mtof(m+d*0.1)*(1+d*0.004)
            pad[s0:s1]+=env*(2*((tt*f)%1)-1)*0.05
    bass[s0:s1]+=np.sin(2*np.pi*mtof(roots[i%4])*tt)*env*0.30
    for k in range(8):  # 8th-note pluck arpeggio
        p0=s0+int(k*beat/2*SR)
        if p0>=s1: break
        L=min(int(0.5*SR),N-p0); tl=np.arange(L)/SR; f=mtof(ch[[0,2,4,3,1,2,4,2][k]]+12)
        arp[p0:p0+L]+=np.sin(2*np.pi*f*tl)*np.exp(-tl*9)*0.10*(1 if k%2==0 else 0.7)
pad=lp(pad,1400); arp=lp(arp,3000)
drums=np.zeros(N); nb=int(DUR/beat)+1; rng=np.random.default_rng(1)
for b in range(nb):
    p=int(b*beat*SR)
    if p>=N: break
    if b%2==0:
        L=min(int(0.35*SR),N-p); tl=np.arange(L)/SR; ph=2*np.pi*np.cumsum(45+75*np.exp(-tl*30))/SR
        drums[p:p+L]+=np.sin(ph)*np.exp(-tl*9)*0.55
    else:
        L=min(int(0.2*SR),N-p); tl=np.arange(L)/SR
        drums[p:p+L]+=bp(rng.normal(0,1,L),900,5000)*np.exp(-tl*22)*0.16
    for h in (0,0.5):
        q=p+int(h*beat*SR); L=min(int(0.06*SR),N-q)
        if L>0: drums[q:q+L]+=hp(rng.normal(0,1,L),7000)*np.exp(-np.arange(L)/SR*60)*(0.05 if h else 0.035)
music=pad+bass+arp+drums
music*=np.minimum(1,t/0.4)
fo=t>DUR-1.6; music[fo]*=np.linspace(1,0,fo.sum())
music=music/np.max(np.abs(music))*0.9
wr("music.wav",np.stack([music,music],1))
# ---- SFX ----
sfx=np.zeros((N,2))
def add(p,sig,pan=0):
    p=int(p*SR); L=min(len(sig),N-p)
    if p<0 or L<=0: return
    sfx[p:p+L,0]+=sig[:L]*(1-pan); sfx[p:p+L,1]+=sig[:L]*(1+pan)
def whoosh(d=0.45,vol=0.22):
    L=int(d*SR); tl=np.linspace(0,1,L); n=rng.normal(0,1,L); out=np.zeros(L)
    for j in range(0,L,1024):  # swept bandpass
        c=300+5000*np.sin(np.pi*tl[j])**2; seg=n[j:j+1024]
        out[j:j+1024]=bp(seg,max(80,c*0.5),min(20000,c*1.6))
    out=lp(out,6000)*np.sin(np.pi*tl)**1.5
    return out/np.max(np.abs(out))*vol
def pop(vol=0.16):
    L=int(0.12*SR); tl=np.arange(L)/SR; f=1400*np.exp(-tl*12)+600
    return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tl*40)*vol
def ding(vol=0.12):
    L=int(0.6*SR); tl=np.arange(L)/SR
    return (np.sin(2*np.pi*1568*tl)+0.5*np.sin(2*np.pi*2349*tl))*np.exp(-tl*7)*vol*np.minimum(1,tl/0.003)
def hit(vol=0.35):
    L=int(0.5*SR); tl=np.arange(L)/SR
    k=np.sin(2*np.pi*np.cumsum(40+90*np.exp(-tl*25))/SR)*np.exp(-tl*7)
    return (k+lp(rng.normal(0,1,L),2500)*np.exp(-tl*18)*0.3)*vol
for tt,kind in json.load(open("sfx.json")):
    if kind=="whoosh": add(tt-0.2,whoosh())
    elif kind=="whoosh_s": add(tt-0.1,whoosh(0.3,0.12))
    elif kind=="pop": add(tt,pop())
    elif kind=="ding": add(tt,ding())
    elif kind=="hit": add(tt-0.02,hit()); add(tt-0.25,whoosh(0.3,0.12))
wr("sfx.wav",sfx)
print("audio len",N/SR)
