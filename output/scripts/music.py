import numpy as np, wave
sr=44100; bpm=96; beat=60/bpm; dur=96.0
n=int(sr*dur); t=np.arange(n)/sr
L=np.zeros(n); R=np.zeros(n)
def note(f): return 440*2**((f-69)/12)
# progression: Am9 - Fmaj7 - C(add9) - G6 , 2 bars each (8 beats)
prog=[[57,60,64,67,71],[53,57,60,64,69],[48,55,62,64,67],[55,59,62,64,69]]
bass=[45,41,48,43]
bar=4*beat; seg=2*bar
rng=np.random.default_rng(3)
def env(length,a,r):
    m=int(length*sr); e=np.ones(m); ai=min(int(a*sr),m//2); ri=min(int(r*sr),m//2)
    e[:ai]=np.linspace(0,1,ai); e[-ri:]*=np.linspace(1,0,ri); return e
k=0; pos=0.0
while pos<dur:
    ch=prog[k%4]; b=bass[k%4]; s=int(pos*sr); m=int(min(seg+1.0,dur-pos)*sr)
    if s+m>n: m=n-s
    if m<=0: break
    tt=np.arange(m)/sr; e=env(m/sr,1.2,1.4)
    for i,p in enumerate(ch):
        f=note(p)
        for det,pan in((-0.12,0.3),(0.12,0.7)):
            ff=f*2**(det/1200*10)
            w=(np.sin(2*np.pi*ff*tt)+0.25*np.sin(4*np.pi*ff*tt)+0.08*np.sin(6*np.pi*ff*tt))*e*0.035
            L[s:s+m]+=w*(1-pan); R[s:s+m]+=w*pan
    # sub bass pulses on each beat
    for bt in range(8):
        bs=s+int(bt*beat*sr); bm=int(beat*0.9*sr)
        if bs+bm>n: break
        tb=np.arange(bm)/sr; eb=np.exp(-tb*3.5)*np.minimum(1,tb*200)
        w=np.sin(2*np.pi*note(b-12)*tb)*eb*0.16
        L[bs:bs+bm]+=w; R[bs:bs+bm]+=w
    k+=1; pos+=seg
# drums (start after 1 bar intro)
nb=int(dur/beat)
for i in range(nb):
    s=int(i*beat*sr)
    if i>=4 and i%2==0:  # soft kick
        m=int(0.35*sr); tk=np.arange(m)/sr; f=50+90*np.exp(-tk*30)
        w=np.sin(2*np.pi*np.cumsum(f)/sr)*np.exp(-tk*9)*0.35
        if s+m<n: L[s:s+m]+=w; R[s:s+m]+=w
    if i>=4 and i%4==2:  # snap/clap
        m=int(0.2*sr); tk=np.arange(m)/sr; w=rng.standard_normal(m)*np.exp(-tk*25)*0.07
        w=np.convolve(w,np.ones(3)/3,'same')
        if s+m<n: L[s:s+m]+=w*0.9; R[s:s+m]+=w*1.1
    if i>=8:  # offbeat hats
        for off,amp in((0.5,0.035),(0.75,0.015)):
            hs=int((i+off)*beat*sr); m=int(0.06*sr); tk=np.arange(m)/sr
            w=np.diff(rng.standard_normal(m+1))*np.exp(-tk*70)*amp
            if hs+m<n: L[hs:hs+m]+=w*0.8; R[hs:hs+m]+=w*1.2
# simple stereo delay "reverb"
for d,g in((0.23,0.25),(0.37,0.18),(0.53,0.12)):
    di=int(d*sr); L[di:]+=R[:-di]*g; R[di:]+=L[:-di]*g*0.9
fade=np.ones(n); fi=int(2*sr); fo=int(4*sr); fade[:fi]=np.linspace(0,1,fi); fade[-fo:]=np.linspace(1,0,fo)
L*=fade; R*=fade
mx=max(abs(L).max(),abs(R).max()); st=np.stack([L,R],1)/mx*0.9
w=wave.open('music.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((st*32767).astype(np.int16).tobytes()); w.close()
