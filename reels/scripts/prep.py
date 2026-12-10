import subprocess, numpy as np, cv2, mediapipe as mp
from mediapipe.tasks.python import vision, BaseOptions
W,H=1080,1920
dec=subprocess.Popen(["ffmpeg","-v","error","-i","src/video.mp4","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
enc=subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-","-c:v","libx264","-crf","12","-preset","medium","-pix_fmt","yuv420p","blurred.mp4"],stdin=subprocess.PIPE)
seg=vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path="seg.tflite"),running_mode=vision.RunningMode.VIDEO,output_confidence_masks=True))
# gentle grade LUT: soft S-curve
x=np.arange(256)/255.0
curve=np.clip(x+0.06*np.sin(2*np.pi*(x-0.5))*-1*0+0.08*(x-0.5)*(1-np.abs(2*x-1)) ,0,1)
s=x+0.10*(x-0.5)*(1-np.abs(2*x-1))*2
lut=np.clip(s*255,0,255).astype(np.uint8)
lutR=np.clip(lut.astype(int)+3,0,255).astype(np.uint8); lutB=np.clip(lut.astype(int)-3,0,255).astype(np.uint8)
prev=None;i=0
while True:
    buf=dec.stdout.read(W*H*3)
    if len(buf)<W*H*3: break
    f=np.frombuffer(buf,np.uint8).reshape(H,W,3)
    r=seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(f)),int(i*1000/30))
    bg=r.confidence_masks[0].numpy_view().astype(np.float32)
    m=1-bg
    m=cv2.resize(m,(W,H),interpolation=cv2.INTER_LINEAR)
    m=np.clip((m-0.35)/0.4,0,1)
    m=cv2.GaussianBlur(m,(0,0),3)
    if prev is not None: m=0.55*m+0.45*prev
    prev=m
    ff=f.astype(np.float32)
    sw,sh=270,480
    small=cv2.resize(ff,(sw,sh),interpolation=cv2.INTER_AREA)
    ms=cv2.resize(m,(sw,sh),interpolation=cv2.INTER_AREA)
    inv=(1-ms)[...,None]
    num=cv2.GaussianBlur(small*inv,(0,0),5.5); den=cv2.GaussianBlur(inv,(0,0),5.5)[...,None]+1e-4
    bb=num/den
    bb=cv2.resize(bb,(W,H),interpolation=cv2.INTER_CUBIC)*0.88
    out=ff*m[...,None]+bb*(1-m[...,None])
    o=np.clip(out,0,255).astype(np.uint8)
    o[...,0]=lutR[o[...,0]];o[...,1]=lut[o[...,1]];o[...,2]=lutB[o[...,2]]
    enc.stdin.write(o.tobytes());i+=1
enc.stdin.close();enc.wait();print("frames",i)
