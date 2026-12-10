import sys
from fontTools.ttLib import TTFont
from fontTools.merge import Merger
out=sys.argv[1]; srcs=sys.argv[2:]
tmp=[]
for i,s in enumerate(srcs):
    f=TTFont(s); f.flavor=None
    p=f"/tmp/claude-0/s/262099285499/scratchpad/assets/fonts/_t{i}.ttf"; f.save(p); tmp.append(p)
try:
    m=Merger().merge(tmp); m.save(out)
except Exception as e:
    print("merge fail",e); 
