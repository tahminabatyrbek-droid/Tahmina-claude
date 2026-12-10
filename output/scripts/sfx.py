import numpy as np, wave
sr=48000; rng=np.random.default_rng(7)
def save(name,x):
    x=x/np.abs(x).max()*0.9
    st=np.stack([x,x],1) if x.ndim==1 else x
    w=wave.open(f'sfx/{name}.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((st*32767).astype(np.int16).tobytes()); w.close()
def onepole_lp(x,fc):
    a=np.exp(-2*np.pi*fc/sr); y=np.zeros_like(x); s=0.0
    for i in range(len(x)): s=(1-a)*x[i]+a*s; y[i]=s
    return y
def svf_bp(x,fcs,q=2.0):
    low=band=0.0; y=np.zeros_like(x)
    for i in range(len(x)):
        f=2*np.sin(np.pi*fcs[i]/sr); high=x[i]-low-band/q; band+=f*high; low+=f*band; y[i]=band
    return y
# whoosh: swept bandpass noise, stereo pan movement
n=int(0.6*sr); t=np.arange(n)/sr
env=np.sin(np.pi*np.clip(t/0.6,0,1))**2.2*np.exp(-t*1.5)
fc=400+2600*np.sin(np.pi*t/0.6)**1.5
x=svf_bp(rng.standard_normal(n),fc,1.4)*env
pan=np.clip(t/0.6,0,1)
save('whoosh',np.stack([x*(1.2-pan),x*(0.2+pan)],1))
# cash counting: fast paper flicks
n=int(1.7*sr); x=np.zeros(n); tt=0.0
while tt<1.55:
    i=int(tt*sr); m=int(0.035*sr); k=np.arange(m)/sr
    b=rng.standard_normal(m)*np.exp(-k*130)*(0.6+0.4*rng.random())
    b=b-onepole_lp(b,1500)  # highpass
    x[i:i+m]+=b; tt+=1/17+rng.normal(0,0.004)
x*=np.minimum(1,np.arange(n)/(0.05*sr))*np.minimum(1,(n-np.arange(n))/(0.15*sr))
save('cash_count',x)
# cash register: mechanical clunk + bell 'ching'
n=int(1.4*sr); t=np.arange(n)/sr; x=np.zeros(n)
m=int(0.06*sr); k=np.arange(m)/sr; cl=rng.standard_normal(m)*np.exp(-k*90); x[:m]+=onepole_lp(cl,2500)*0.8
x[:m]+=np.sin(2*np.pi*180*k)*np.exp(-k*60)*0.5
for off in (0.07,0.12):
    i=int(off*sr); tb=t[:n-i]
    bell=sum(a*np.sin(2*np.pi*f*tb)*np.exp(-tb*d) for f,a,d in ((2093,1,4),(2637,.7,5),(3520,.5,6.5),(4186,.35,8),(5274,.2,10)))
    x[i:]+=bell*(0.55 if off==0.07 else 0.35)
save('cash_register',x)
