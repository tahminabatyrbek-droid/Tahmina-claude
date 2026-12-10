import subprocess, numpy as np
W,H=1080,1920
x=np.arange(256)/255.0; s=x+0.10*(x-0.5)*(1-np.abs(2*x-1))*2
lut=np.clip(s*255,0,255).astype(np.uint8)
lutR=np.clip(lut.astype(int)+3,0,255).astype(np.uint8); lutB=np.clip(lut.astype(int)-3,0,255).astype(np.uint8)
dec=subprocess.Popen(["ffmpeg","-v","error","-i","src/video.mp4","-vf","fps=30,scale=1080:1920:flags=lanczos,unsharp=5:5:0.35","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
enc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-c:v","libx264","-crf","12","-preset","medium","-pix_fmt","yuv420p","graded.mp4"],stdin=subprocess.PIPE)
while True:
    b=dec.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    o=np.frombuffer(b,np.uint8).reshape(H,W,3).copy()
    o[...,0]=lutR[o[...,0]];o[...,1]=lut[o[...,1]];o[...,2]=lutB[o[...,2]]
    enc.stdin.write(o.tobytes())
enc.stdin.close();enc.wait()
