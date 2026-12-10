# keep-segments of source (seconds); removed = pauses between sentences
CUTS=[(6.53,6.72),(22.68,22.97),(44.52,44.75),(53.17,53.38),(55.81,56.10),(61.03,61.29),(80.56,80.90),(83.24,83.55)]
START=0.20; END=94.30
def keeps():
    k=[];s=START
    for a,b in CUTS: k.append((s,a)); s=b
    k.append((s,END)); return k
def src2out(t):
    o=0.0
    for a,b in keeps():
        if t<a: return o
        if t<=b: return o+(t-a)
        o+=b-a
    return o
TOTAL=sum(b-a for a,b in keeps())
